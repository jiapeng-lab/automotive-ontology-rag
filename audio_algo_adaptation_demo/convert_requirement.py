#!/usr/bin/env python3
"""
新需求转换器：输入任意一条（或一批）车企新需求 -> 走 OG-RAG 本体超图匹配 -> 转换成内部标准工程需求。

双模式运行（零外部依赖，纯 Python 3 标准库）：
1. 默认【离线确定性模式】：无需 API Key，直接基于 OG-RAG 超图召回 + 实体模板生成结构化内部需求与待澄清项。
2. 可选【大模型增强模式】：设置环境变量 LLM_API_KEY（及可选 LLM_BASE_URL、LLM_MODEL）后，
   自动通过 OpenAI 兼容接口调用大模型，基于 OG-RAG 精准超边上下文生成更自然的内部工程需求。

用法示例：
  python3 convert_requirement.py
  python3 convert_requirement.py "希望高速粗糙路面胎噪明显降低，且主副驾听导航和看视频互不打扰"
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

from input_loader import load_requirements_from_path
from llm_client import OpenAICompatClient
from og_rag_adapted import OGRAGHypergraph, build_ontology_mapped_factual_blocks

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "output"


DEFAULT_NEW_OEM_REQUIREMENTS = [
    {
        "input_id": "NEW-OEM-01",
        "oem": "新客户-车企D",
        "text": "希望新款纯电 SUV 在高速粗糙路面下胎噪和路面轰鸣明显降低，同时前排主副驾听导航和看视频互不打扰。",
    },
    {
        "input_id": "NEW-OEM-02",
        "oem": "新客户-车企D",
        "text": "全车需要营造3D天空全景沉浸环绕声场，但受造型限制暂不打算在顶棚开孔装天空喇叭，同时希望优化蓝牙流媒体音质。",
    },
    {
        "input_id": "NEW-OEM-03",
        "oem": "新客户-车企E",
        "text": "电动车需要配一套随油门线性变化的运动模拟声浪，并且满足低速行人告警 AVAS 法规要求。",
    },
    {
        "input_id": "NEW-OEM-04",
        "oem": "新客户-车企E",
        "text": "要求实现全车 RNC 主动路噪消除 >=6dB，且主驾支持头枕私密通话，目前平台仅有 12 路功放和 2 颗前桥加速度计。",
    },
]


def split_clauses(text: str) -> list[str]:
    """将复合车企需求拆成多个子诉求，避免多诉求互相稀释检索分"""
    parts = re.split(r"[，,。；;！!？?\n]|(?:同时|并且|且|以及|另外|但是|但)", text)
    cleaned = [p.strip() for p in parts if len(p.strip()) >= 4]
    return cleaned or [text.strip()]


def extract_explicit_numbers(text: str) -> dict[str, Any]:
    """轻量抽取原文中显式提到的数值线索，用于自动判断是否需要生成 Open Point"""
    info: dict[str, Any] = {}
    m_db = re.search(r"(>=|≥|达到|至少)?\s*(\d+(?:\.\d+)?)\s*dB", text, re.I)
    if m_db:
        info["target_db"] = float(m_db.group(2))
    m_ch = re.search(r"(\d+)\s*(?:路|通道|ch).*?功放|功放.*?(\d+)\s*(?:路|通道|ch)", text, re.I)
    if m_ch:
        info["amp_channels"] = int(m_ch.group(1) or m_ch.group(2))
    m_acc = re.search(r"(\d+)\s*[颗个只].*?加速度计", text)
    if m_acc:
        info["accelerometers"] = int(m_acc.group(1))
    if re.search(r"不.*顶棚|无.*天空|没.*天空|不打算.*顶棚", text):
        info["no_roof_speaker"] = True
    if re.search(r"主副驾|双区", text):
        info["dual_zone_requested"] = True
    if re.search(r"仅主驾|主驾.*头枕", text) and not info.get("dual_zone_requested"):
        info["driver_only_headrest"] = True
    return info


def extract_entities_with_llm_or_local(
    req_text: str,
    client: OpenAICompatClient,
    algo_db: dict[str, dict[str, Any]],
) -> tuple[list[str], dict[str, Any], dict[str, Any] | None]:
    """
    阶段 1（入口实体抽取）：
    - 若已配置 DeepSeek / 内网自部署模型，用 LLM 严格按实体 Schema 抽取原子诉求、硬件约束与显式数值；
    - 未配置 API 时，自动回退到本地正则拆句与数值抽取。
    """
    local_clues = extract_explicit_numbers(req_text)
    if not client.enabled:
        return split_clauses(req_text), local_clues, None

    algo_brief = "\n".join(
        f"- {a['algo_id']}: {a['standard_name']}（别名: {', '.join(a['oem_aliases'])}）"
        for a in algo_db.values()
    )
    sys_prompt = (
        "你是汽车音响需求实体抽取专家。请把车企原始需求严格抽取为 JSON 对象，"
        "不得编造原文未提到的数值或硬件。必须输出以下字段：\n"
        "{\n"
        '  "sub_intents": ["拆解后的原子需求子句1", "..."],\n'
        '  "candidate_algo_ids": ["从下方算法清单中匹配的 algo_id"],\n'
        '  "target_db": null或数字,\n'
        '  "amp_channels": null或整数,\n'
        '  "accelerometers": null或整数,\n'
        '  "no_roof_speaker": true或false,\n'
        '  "dual_zone_requested": true或false,\n'
        '  "driver_only_headrest": true或false,\n'
        '  "extra_constraints": ["原文中其他显式条件或约束"]\n'
        "}"
    )
    user_prompt = f"【内部标准算法清单】\n{algo_brief}\n\n【车企原始需求】\n{req_text}"
    try:
        extracted = client.chat_json(sys_prompt, user_prompt)
        clauses = extracted.get("sub_intents") or split_clauses(req_text)
        clues = dict(local_clues)
        for k in ("target_db", "amp_channels", "accelerometers"):
            if extracted.get(k) is not None:
                clues[k] = extracted[k]
        for k in ("no_roof_speaker", "dual_zone_requested", "driver_only_headrest"):
            if extracted.get(k) is True:
                clues[k] = True
        return clauses, clues, extracted
    except Exception as exc:
        return split_clauses(req_text), local_clues, {"error": str(exc)}


def retrieve_algo_hyperedges_for_new_req(
    req_text: str,
    clauses: list[str],
    hg: OGRAGHypergraph,
    algo_db: dict[str, dict[str, Any]],
    llm_extracted: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    阶段 2（OG-RAG 超图匹配）：对拆分后的每个子诉求跑 OG-RAG 检索，聚合命中到的算法本体超边。
    """
    matched_algo_ids: list[str] = []
    retrieval_traces: list[dict[str, Any]] = []

    # 若入口 LLM 已识别出高置信度候选算法 ID，保留并交由 OG-RAG 核验
    if llm_extracted and isinstance(llm_extracted.get("candidate_algo_ids"), list):
        for aid in llm_extracted["candidate_algo_ids"]:
            if aid in algo_db and aid not in matched_algo_ids:
                matched_algo_ids.append(aid)

    for clause in clauses:
        res = hg.og_retrieve(clause, k=6, max_hyperedges=3)
        clause_algos: list[str] = []

        # 优先使用 OG-RAG 召回出的算法超边
        for e in res["selected_hyperedges"]:
            eid = e["edge_id"]
            if eid.startswith("E-ALGO-"):
                aid = eid.replace("E-ALGO-", "", 1)
                algo = algo_db[aid]
                alias_hit = any(a.lower() in clause.lower() for a in algo["oem_aliases"])
                sim_hit = hg.similarity(clause, algo["standard_name"] + " " + " ".join(algo["oem_aliases"])) >= 0.14
                if alias_hit or sim_hit:
                    if aid not in clause_algos:
                        clause_algos.append(aid)
                    if aid not in matched_algo_ids:
                        matched_algo_ids.append(aid)

        retrieval_traces.append(
            {
                "clause": clause,
                "selected_edges": [e["edge_id"] for e in res["selected_hyperedges"]],
                "matched_algos": clause_algos,
            }
        )

    # 兜底：若整句触发别名而拆句丢失上下文，补查整句
    if not matched_algo_ids:
        for aid, algo in algo_db.items():
            if any(a.lower() in req_text.lower() for a in algo["oem_aliases"]):
                matched_algo_ids.append(aid)

    matched_algos = [algo_db[aid] for aid in matched_algo_ids]
    return matched_algos, retrieval_traces


def convert_offline(
    input_id: str,
    oem: str,
    req_text: str,
    matched_algos: list[dict[str, Any]],
    hg: OGRAGHypergraph,
    clues: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """确定性实体规则展开：将 OG-RAG 命中的算法超边展开为标准化内部工程需求 + 待澄清清单"""
    clues = clues if clues is not None else extract_explicit_numbers(req_text)
    internal_reqs: list[dict[str, Any]] = []
    open_points: list[str] = []
    seq = 1

    total_mips = 0
    total_ram = 0.0

    for algo in matched_algos:
        aid = algo["algo_id"]
        total_mips += algo["dsp_mips"]
        total_ram += algo["dsp_ram_mb"]

        # 1) 核心算法集成内部需求
        mode_note = "完整版方案"
        if aid == "ALGO-SS3D" and clues.get("no_roof_speaker"):
            mode_note = f"降级方案：{algo['degraded_mode_name']}（因客户明确不布置顶棚天空喇叭）"
        elif aid == "ALGO-ACTIVENX-RNC" and clues.get("accelerometers", 99) < 4:
            mode_note = (
                f"受限降级：{algo['degraded_mode_name']}（客户仅提供 {clues['accelerometers']} 颗加速度计，满血需 >=4 颗）"
            )
        elif aid == "ALGO-SEAT-ZONE" and clues.get("driver_only_headrest"):
            mode_note = f"单区方案：{algo['degraded_mode_name']}"

        metric_desc = f"DSP 预算 {algo['dsp_mips']} MIPS / {algo['dsp_ram_mb']} MB；功放独立通道 >= {algo['min_independent_amp_channels']} 路"
        if aid == "ALGO-ACTIVENX-RNC":
            if "target_db" in clues:
                metric_desc = f"30-300Hz 路噪消除目标 >= {clues['target_db']} dB；" + metric_desc
            else:
                open_points.append("【RNC 指标缺失】车企未明确 30-300Hz 目标降噪量（dB）与测试路面/车速工况，需确认是否按基线 >=5dB 验收。")
            if "accelerometers" not in clues:
                open_points.append("【RNC 传感器待确认】需确认前后桥悬架是否预留 >=4 颗三轴加速度计及座舱 >=4 颗误差麦。")
            elif clues["accelerometers"] < 4 and clues.get("target_db", 0) >= 5:
                open_points.append(
                    f"【RNC 指标与硬件冲突】客户要求 >={clues['target_db']}dB 但仅配 {clues['accelerometers']} 颗加速度计，需与客户对齐：补齐后桥 2 颗加速度计，或将降噪验收指标降为 2.5~3.5dB。"
                )

        if aid == "ALGO-SS3D" and not clues.get("no_roof_speaker"):
            open_points.append("【3D 声场硬件待确认】需确认顶棚是否布置 2~4 颗物理天空喇叭(ROOF_HEIGHT)；若无则切换至 SS3D-2D 虚拟高度方案。")

        if aid == "ALGO-SEAT-ZONE" and clues.get("dual_zone_requested"):
            open_points.append("【双区声区硬件待确认】实现主副驾双区独立需副驾同样配置 2 颗独立通道头枕喇叭（共占 4 路功放），需确认副驾座椅选装配置。")

        internal_reqs.append(
            {
                "internal_req_id": f"{input_id}-INT-{seq:02d}",
                "module": "软件算法 / Audio DSP",
                "standard_requirement": f"集成并标定 {algo['standard_name']}（{mode_note}）",
                "quantified_constraints": metric_desc,
                "hardware_dependencies": (
                    f"满血喇叭拓扑: {', '.join(algo['required_speakers_full'])}"
                    + (
                        f"；降级最低拓扑: {', '.join(algo['required_speakers_degraded'])}"
                        if algo["required_speakers_degraded"] != algo["required_speakers_full"]
                        else ""
                    )
                ),
                "engineering_note": algo["upgrade_suggestion"],
                "ontology_source": f"E-ALGO-{aid} ({hg.edges[f'E-ALGO-{aid}'].source})",
            }
        )
        seq += 1

        # 2) 自动展开隐含传感器 / 总线前置子需求（车企原文常漏写，靠本体超边自动补全）
        if algo.get("sensor_constraints"):
            sc_text = "；".join(
                f"{s['param']} {s['op']} {s['value']}{s.get('unit','')}（{s['desc']}）"
                for s in algo["sensor_constraints"]
            )
            internal_reqs.append(
                {
                    "internal_req_id": f"{input_id}-INT-{seq:02d}",
                    "module": "整车传感与总线接口（隐含前置展开）",
                    "standard_requirement": f"为 {algo['algo_id']} 提供配套传感器、总线延迟与安全通道支撑",
                    "quantified_constraints": sc_text,
                    "hardware_dependencies": "需与整车电子电气架构/线束团队在立项期冻结接口",
                    "engineering_note": algo["degraded_explanation"],
                    "ontology_source": f"E-ALGO-{aid} -> 传感器与总线约束(sensor_requirements)",
                }
            )
            seq += 1

    # 3) 自动追加系统级资源核算子需求（多算法叠加时尤为关键）
    if len(matched_algos) >= 2:
        amp_note = (
            f"客户当前仅提供 {clues['amp_channels']} 路功放，需核算喇叭独立通道占用是否超限"
            if "amp_channels" in clues
            else "客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量"
        )
        if "amp_channels" not in clues:
            open_points.append("【平台基线缺失】车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。")
        internal_reqs.append(
            {
                "internal_req_id": f"{input_id}-INT-{seq:02d}",
                "module": "系统资源与平台架构（跨算法核算）",
                "standard_requirement": f"核算 {len(matched_algos)} 项叠加算法的总 DSP 算力、内存及功放独立通道余量",
                "quantified_constraints": f"本次转换涉及算法合计需 DSP >= {total_mips} MIPS、RAM >= {round(total_ram, 2)} MB",
                "hardware_dependencies": amp_note,
                "engineering_note": "多算法并发运行需在平台选型阶段预留 >=15% DSP 算力余量。",
                "ontology_source": "多算法超边资源聚合核算 (KAG 规则层)",
            }
        )

    return {
        "input_id": input_id,
        "oem": oem,
        "raw_requirement": req_text,
        "matched_algo_ids": [a["algo_id"] for a in matched_algos],
        "internal_requirements": internal_reqs,
        "open_points": open_points,
    }


def maybe_enhance_with_llm(
    converted: dict[str, Any],
    hg: OGRAGHypergraph,
    client: OpenAICompatClient,
) -> str | None:
    """
    阶段 3（出口大模型增强）：仅当配置了 DeepSeek / 自部署 OpenAI 兼容模型时调用。
    未配置时返回 None，完全不影响离线模式运行。
    """
    if not client.enabled:
        return None

    context_edges = [
        json.dumps(hg.edges[f"E-ALGO-{aid}"].to_dict_fact(), ensure_ascii=False)
        for aid in converted["matched_algo_ids"]
        if f"E-ALGO-{aid}" in hg.edges
    ]

    prompt = (
        "你是汽车音响系统架构师。请严格基于下面 OG-RAG 检索到的【内部本体超边事实】"
        "与【确定性规则展开草稿】，将车企原始需求改写为清晰、专业、可直接交付研发评审的内部工程需求清单，"
        "严禁编造本体和原文未提及的硬件参数，缺失参数必须列入待澄清项。\n\n"
        f"【车企原始需求】\n{converted['raw_requirement']}\n\n"
        "【OG-RAG 命中的内部本体超边事实】\n"
        + "\n".join(context_edges)
        + "\n\n【确定性规则展开草稿】\n"
        + json.dumps(converted["internal_requirements"], ensure_ascii=False, indent=2)
        + "\n\n【自动识别的待澄清项】\n"
        + json.dumps(converted["open_points"], ensure_ascii=False, indent=2)
    )

    try:
        return client.chat(
            "你是严谨的汽车声学与座舱系统需求工程专家，输出简洁、分点清晰、严格可溯源。",
            prompt,
            temperature=0.1,
        )
    except Exception as exc:
        return f"[LLM 调用失败，已自动回退离线确定性结果: {exc}]"


def render_markdown(items: list[dict[str, Any]], client: OpenAICompatClient) -> str:
    mode = (
        f"大模型增强模式 (OG-RAG + `{client.model}` @ `{client.base_url}`)"
        if client.enabled
        else "离线确定性模式 (零 API / OG-RAG 超图 + 规则展开)"
    )
    lines = [
        "# 车企新需求 → 内部标准需求 转换结果",
        "",
        f"> 运行模式：**{mode}**",
        "",
    ]
    for item in items:
        src_line = f"- **外部来源文件**：`{item['source_ref']}`" if item.get("source_ref") else ""
        lines.extend(
            [
                f"## {item['input_id']}（{item['oem']}）",
                *([src_line] if src_line else []),
                f"- **车企原始新需求**：{item['raw_requirement']}",
                f"- **OG-RAG 命中的内部算法本体**：`{', '.join(item['matched_algo_ids']) or '未命中'}`",
                "",
                "| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for r in item["internal_requirements"]:
            lines.append(
                f"| `{r['internal_req_id']}` | {r['module']} | {r['standard_requirement']} | {r['quantified_constraints']} | {r['hardware_dependencies']} | `{r['ontology_source']}` |"
            )
        lines.append("")
        if item["open_points"]:
            lines.append("- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：")
            for op in item["open_points"]:
                lines.append(f"  - {op}")
            lines.append("")
        if item.get("llm_refined"):
            lines.extend(["- **大模型润色版内部需求**：", "", item["llm_refined"], ""])
    return "\n".join(lines)


def write_csv(items: list[dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "车企需求ID",
                "车企来源",
                "车企原始需求",
                "内部需求ID",
                "归属模块",
                "转换后的内部标准需求",
                "量化指标与约束",
                "隐含硬件与喇叭依赖",
                "工程建议",
                "待澄清项_OpenPoints",
                "本体溯源",
            ]
        )
        for item in items:
            op_str = " | ".join(item["open_points"])
            for r in item["internal_requirements"]:
                w.writerow(
                    [
                        item["input_id"],
                        item["oem"],
                        item["raw_requirement"],
                        r["internal_req_id"],
                        r["module"],
                        r["standard_requirement"],
                        r["quantified_constraints"],
                        r["hardware_dependencies"],
                        r["engineering_note"],
                        op_str,
                        r["ontology_source"],
                    ]
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="车企多格式新需求 -> 内部标准工程需求转换器（支持 .xlsx/.docx/.csv/.reqif/.md/.txt/.json/.pdf 或目录）"
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="可选：直接输入一句车企新需求文本（若未指定 --input）",
    )
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        default=None,
        help="输入车企需求文件或整个目录（支持 .xlsx / .docx / .csv / .reqif / .md / .txt / .json / .pdf）",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="强制使用零 API 离线确定性模式（不调用外部大模型）",
    )
    parser.add_argument(
        "--out-prefix",
        type=str,
        default="converted_internal_requirements",
        help="输出文件名前缀（默认 converted_internal_requirements）",
    )
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    client = OpenAICompatClient(BASE_DIR)
    if args.offline:
        client.api_key = ""

    blocks = build_ontology_mapped_factual_blocks()
    hg = OGRAGHypergraph(blocks)
    algos_list = json.loads((BASE_DIR / "internal_algo_ontology.json").read_text(encoding="utf-8"))
    algo_db = {a["algo_id"]: a for a in algos_list}

    if args.input:
        inputs = load_requirements_from_path(args.input)
        print(f"已从多格式输入 [{args.input}] 解析出 {len(inputs)} 条车企需求。")
    elif args.text:
        custom_text = " ".join(args.text).strip()
        inputs = [{"input_id": "CUSTOM-01", "oem": "自定义输入", "text": custom_text, "source_ref": "CLI"}]
    else:
        inputs = DEFAULT_NEW_OEM_REQUIREMENTS

    mode_str = f"LLM 增强 ({client.model} @ {client.base_url})" if client.enabled else "离线确定性模式（未调用外部 API）"
    print(f"当前运行模式: {mode_str}")

    outputs: list[dict[str, Any]] = []
    for inp in inputs:
        clauses, clues, llm_extracted = extract_entities_with_llm_or_local(inp["text"], client, algo_db)
        matched_algos, traces = retrieve_algo_hyperedges_for_new_req(
            inp["text"], clauses, hg, algo_db, llm_extracted
        )
        converted = convert_offline(inp["input_id"], inp["oem"], inp["text"], matched_algos, hg, clues)
        if inp.get("source_ref"):
            converted["source_ref"] = inp["source_ref"]
        converted["retrieval_traces"] = traces
        if llm_extracted:
            converted["llm_extracted_entities"] = llm_extracted
        llm_out = maybe_enhance_with_llm(converted, hg, client)
        if llm_out:
            converted["llm_refined"] = llm_out
        outputs.append(converted)

    md_path = OUT_DIR / f"{args.out_prefix}.md"
    csv_path = OUT_DIR / f"{args.out_prefix}.csv"
    md_path.write_text(render_markdown(outputs, client), encoding="utf-8")
    write_csv(outputs, csv_path)

    print(f"转换完成！共处理 {len(outputs)} 条新需求：")
    for item in outputs:
        src = f" [{item['source_ref']}]" if item.get("source_ref") else ""
        print(
            f"  - {item['input_id']}{src} -> 命中 {item['matched_algo_ids']} "
            f"-> 拆解出 {len(item['internal_requirements'])} 条内部标准需求 + {len(item['open_points'])} 条待澄清项"
        )
    print(f"输出文件:\n  - {md_path}\n  - {csv_path}")


if __name__ == "__main__":
    main()
