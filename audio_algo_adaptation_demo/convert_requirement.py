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
    """
    确定性实体规则展开：
    将 OG-RAG 命中的算法超边展开为标准化内部工程需求，并将每条「外部缺失信息/硬件冲突」
    精确挂钩到受影响的内部需求 ID（readiness_status + missing_items + missing_mappings）。
    """
    clues = clues if clues is not None else extract_explicit_numbers(req_text)
    internal_reqs: list[dict[str, Any]] = []
    missing_mappings: list[dict[str, str]] = []
    open_points: list[str] = []
    seq = 1

    def add_missing(
        req_id: str,
        module: str,
        field: str,
        severity: str,
        impact: str,
        question: str,
        target_list: list[dict[str, str]],
    ) -> None:
        entry = {
            "linked_internal_req_id": req_id,
            "linked_module": module,
            "missing_field": field,
            "severity": severity,  # 硬件冲突 / 缺关键输入 / 需确认边界
            "impact": impact,
            "suggested_question": question,
        }
        target_list.append(entry)
        missing_mappings.append(entry)
        open_points.append(f"[{req_id} | {severity}] 缺失「{field}」：{question}")

    total_mips = 0
    total_ram = 0.0

    for algo in matched_algos:
        aid = algo["algo_id"]
        total_mips += algo["dsp_mips"]
        total_ram += algo["dsp_ram_mb"]

        algo_req_id = f"{input_id}-INT-{seq:02d}"
        algo_module = "软件算法 / Audio DSP"
        algo_missing: list[dict[str, str]] = []
        algo_status = "READY"

        # 1) 核心算法集成内部需求
        mode_note = "完整版方案"
        if aid == "ALGO-SS3D" and clues.get("no_roof_speaker"):
            mode_note = f"降级方案：{algo['degraded_mode_name']}（因客户明确不布置顶棚天空喇叭）"
            algo_status = "CONFLICT_GAP"
            add_missing(
                algo_req_id,
                algo_module,
                "物理顶棚天空喇叭 (ROOF_HEIGHT)",
                "硬件冲突",
                "缺少物理天空喇叭，无法交付原生 3D 物理高度声场，已自动切为 SS3D-2D 虚拟高度降级模式。",
                "请客户书面确认接受 SS3D-2D 虚拟高度降级效果，或在顶棚补齐 2~4 颗天空喇叭并升级至 14~16 路功放。",
                algo_missing,
            )
        elif aid == "ALGO-SS3D":
            algo_status = "MISSING_INFO"
            add_missing(
                algo_req_id,
                algo_module,
                "顶棚天空喇叭布置方案 (ROOF_HEIGHT)",
                "缺关键输入",
                "未明确是否有顶棚天空喇叭，直接决定本条内部需求走原生 3D 还是降级 SS3D-2D 算法分支。",
                "请确认车型顶棚是否布置 2~4 颗物理天空喇叭(ROOF_HEIGHT)及对应功放通道数。",
                algo_missing,
            )

        metric_desc = f"DSP 预算 {algo['dsp_mips']} MIPS / {algo['dsp_ram_mb']} MB；功放独立通道 >= {algo['min_independent_amp_channels']} 路"
        if aid == "ALGO-ACTIVENX-RNC":
            if "target_db" in clues:
                metric_desc = f"30-300Hz 路噪消除目标 >= {clues['target_db']} dB；" + metric_desc
            else:
                algo_status = "MISSING_INFO"
                add_missing(
                    algo_req_id,
                    algo_module,
                    "RNC 目标降噪量 (dB) 与测试车速/路面工况",
                    "缺关键输入",
                    "缺少量化验收指标，算法标定团队无法锁定目标收敛深度与验收红线。",
                    "请明确 30-300Hz 粗糙路面目标降噪量（如是否按 >=5dB @ 60km/h 验收）。",
                    algo_missing,
                )
            if clues.get("accelerometers", 99) < 4:
                mode_note = (
                    f"受限降级：{algo['degraded_mode_name']}（客户仅提供 {clues['accelerometers']} 颗加速度计，满血需 >=4 颗）"
                )
                algo_status = "CONFLICT_GAP"
                add_missing(
                    algo_req_id,
                    algo_module,
                    f"后桥底盘加速度计（当前仅 {clues['accelerometers']} 颗 / 满血需 >=4 颗）",
                    "硬件冲突",
                    "加速度计不足导致无法覆盖后轮激励，全车降噪量预计衰减至 2.5~3.5dB，无法达到 >=5dB 目标。",
                    f"当前仅配 {clues['accelerometers']} 颗加速度计，请确认后桥补齐 2 颗加速度计，或将验收标准降级为前排 RNC-Lite（2.5~3.5dB）。",
                    algo_missing,
                )

        if aid == "ALGO-SEAT-ZONE":
            if clues.get("driver_only_headrest"):
                mode_note = f"单区方案：{algo['degraded_mode_name']}"
            elif clues.get("dual_zone_requested"):
                algo_status = "MISSING_INFO"
                add_missing(
                    algo_req_id,
                    algo_module,
                    "副驾头枕喇叭及独立功放通道 (HEADREST_PASSENGER)",
                    "缺关键输入",
                    "若副驾未配独立通道头枕喇叭，本条内部需求无法实现主副驾双区隔离，只能降级为主驾单区。",
                    "请确认副驾座椅是否同步配置 2 颗独立功放通道驱动的头枕喇叭（共占 4 路功放）。",
                    algo_missing,
                )
            else:
                algo_status = "MISSING_INFO"
                add_missing(
                    algo_req_id,
                    algo_module,
                    "头枕喇叭覆盖座椅范围（仅主驾 / 主副驾双区）",
                    "需确认边界",
                    "未明确头枕声区覆盖范围，影响算法通道拓扑与功放选型。",
                    "请确认独立声区是仅支持主驾头枕，还是主副驾双区独立。",
                    algo_missing,
                )

        if aid == "ALGO-AUDIO-RESTORE":
            algo_status = "MISSING_INFO"
            add_missing(
                algo_req_id,
                algo_module,
                "A柱独立高音单元配置与蓝牙编解码格式",
                "需确认边界",
                "缺独立高音(FRONT_TWEETER)会影响 12kHz 以上修复听感，且蓝牙编码格式影响标定参数。",
                "请确认前排是否配独立高音单元，以及车机蓝牙支持的主流音频编解码协议（SBC/AAC/LDAC）。",
                algo_missing,
            )

        internal_reqs.append(
            {
                "internal_req_id": algo_req_id,
                "module": algo_module,
                "readiness_status": algo_status,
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
                "missing_items": algo_missing,
                "engineering_note": algo["upgrade_suggestion"],
                "ontology_source": f"E-ALGO-{aid} ({hg.edges[f'E-ALGO-{aid}'].source})",
            }
        )
        seq += 1

        # 2) 自动展开隐含传感器 / 总线前置子需求（车企原文常漏写，靠本体超边自动补全）
        if algo.get("sensor_constraints"):
            sensor_req_id = f"{input_id}-INT-{seq:02d}"
            sensor_module = "整车传感与总线接口（隐含前置展开）"
            sensor_missing: list[dict[str, str]] = []
            sensor_status = "MISSING_INFO"

            if aid == "ALGO-ACTIVENX-RNC":
                if "accelerometers" not in clues:
                    add_missing(
                        sensor_req_id,
                        sensor_module,
                        "底盘加速度计数量、座舱误差麦数量及 A2B 回传延迟",
                        "缺关键输入",
                        "车企原需求完全未提及 RNC 必需传感器与 A2B 延迟，无法冻结电子电气与线束接口。",
                        "请补充整车底盘三轴加速度计数量（满血>=4颗）、座舱误差麦数量（>=4颗）及 A2B 环路延迟（<=1.5ms）。",
                        sensor_missing,
                    )
                else:
                    add_missing(
                        sensor_req_id,
                        sensor_module,
                        "座舱误差麦数量 (>=4颗) 与 A2B 环路延迟 (<=1.5ms)",
                        "缺关键输入",
                        "原文仅给出了加速度计数量，尚未提供座舱误差麦与 A2B 总线延迟基线。",
                        "请补充座舱误差参考麦克风数量及 A2B 端到端音频回传延迟指标。",
                        sensor_missing,
                    )
            elif aid == "ALGO-ESE-AVAS":
                add_missing(
                    sensor_req_id,
                    sensor_module,
                    "车外 AVAS 独立 ASIL-B 安全通道与 CAN-FD 车速信号周期",
                    "需确认边界",
                    "车外 AVAS 涉及法规与功能安全，需确认是否已预留独立安全功放通道且 CAN-FD 刷新 <=20ms。",
                    "请确认功放侧是否具备独立 ASIL-B 车外 AVAS 安全通道，及油门/车速 CAN-FD 周期是否 <=20ms。",
                    sensor_missing,
                )

            sc_text = "；".join(
                f"{s['param']} {s['op']} {s['value']}{s.get('unit','')}（{s['desc']}）"
                for s in algo["sensor_constraints"]
            )
            internal_reqs.append(
                {
                    "internal_req_id": sensor_req_id,
                    "module": sensor_module,
                    "readiness_status": sensor_status if sensor_missing else "READY",
                    "standard_requirement": f"为 {algo['algo_id']} 提供配套传感器、总线延迟与安全通道支撑",
                    "quantified_constraints": sc_text,
                    "hardware_dependencies": "需与整车电子电气架构/线束团队在立项期冻结接口",
                    "missing_items": sensor_missing,
                    "engineering_note": algo["degraded_explanation"],
                    "ontology_source": f"E-ALGO-{aid} -> 传感器与总线约束(sensor_requirements)",
                }
            )
            seq += 1

    # 3) 自动追加系统级资源核算子需求（多算法叠加时尤为关键）
    if len(matched_algos) >= 2:
        sys_req_id = f"{input_id}-INT-{seq:02d}"
        sys_module = "系统资源与平台架构（跨算法核算）"
        sys_missing: list[dict[str, str]] = []
        amp_note = (
            f"客户当前仅提供 {clues['amp_channels']} 路功放，需核算喇叭独立通道占用是否超限"
            if "amp_channels" in clues
            else "客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量"
        )
        if "amp_channels" not in clues:
            add_missing(
                sys_req_id,
                sys_module,
                "整车喇叭清单、功放独立通道数及 DSP 可用算力/内存",
                "缺关键输入",
                f"本次叠加算法合计至少消耗 {total_mips} MIPS / {round(total_ram, 2)} MB，缺少硬件基线无法判断平台是否超载。",
                "请提供整车扬声器清单（含无源分频说明）、功放独立通道数以及 DSP 可用 MIPS / RAM 上限。",
                sys_missing,
            )
        else:
            add_missing(
                sys_req_id,
                sys_module,
                "DSP 芯片可用 MIPS/RAM 上限与喇叭通道分配表",
                "缺关键输入",
                f"已知 {clues['amp_channels']} 路功放，但缺少 DSP 算力上限与无源分频信息，无法验证 {total_mips} MIPS 是否超限。",
                "请补充当前平台 DSP 可用 MIPS/RAM 预算及整车喇叭独立通道占用表。",
                sys_missing,
            )

        internal_reqs.append(
            {
                "internal_req_id": sys_req_id,
                "module": sys_module,
                "readiness_status": "MISSING_INFO" if sys_missing else "READY",
                "standard_requirement": f"核算 {len(matched_algos)} 项叠加算法的总 DSP 算力、内存及功放独立通道余量",
                "quantified_constraints": f"本次转换涉及算法合计需 DSP >= {total_mips} MIPS、RAM >= {round(total_ram, 2)} MB",
                "hardware_dependencies": amp_note,
                "missing_items": sys_missing,
                "engineering_note": "多算法并发运行需在平台选型阶段预留 >=15% DSP 算力余量。",
                "ontology_source": "多算法超边资源聚合核算 (KAG 规则层)",
            }
        )

    readiness_summary = {
        "total_internal_reqs": len(internal_reqs),
        "ready": sum(1 for r in internal_reqs if r["readiness_status"] == "READY"),
        "missing_info": sum(1 for r in internal_reqs if r["readiness_status"] == "MISSING_INFO"),
        "conflict_gap": sum(1 for r in internal_reqs if r["readiness_status"] == "CONFLICT_GAP"),
        "total_missing_items": len(missing_mappings),
    }

    return {
        "input_id": input_id,
        "oem": oem,
        "raw_requirement": req_text,
        "matched_algo_ids": [a["algo_id"] for a in matched_algos],
        "readiness_summary": readiness_summary,
        "internal_requirements": internal_reqs,
        "missing_mappings": missing_mappings,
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
    status_map = {
        "READY": "🟢 可直接立项",
        "MISSING_INFO": "🟡 缺信息待澄清",
        "CONFLICT_GAP": "🔴 硬件冲突/需降级",
    }
    lines = [
        "# 车企新需求 → 内部标准需求转换与缺失项映射报告",
        "",
        f"> 运行模式：**{mode}**",
        "",
    ]
    for item in items:
        src_line = f"- **外部来源文件**：`{item['source_ref']}`" if item.get("source_ref") else ""
        rs = item.get("readiness_summary", {})
        sum_line = (
            f"- **完备度统计**：共拆解 **{rs.get('total_internal_reqs', 0)}** 条内部需求"
            f"（🟢 就绪 {rs.get('ready', 0)} / 🟡 缺信息 {rs.get('missing_info', 0)} / 🔴 冲突 {rs.get('conflict_gap', 0)}，"
            f"共定位 **{rs.get('total_missing_items', 0)}** 项外部缺失输入）"
        )
        lines.extend(
            [
                f"## {item['input_id']}（{item['oem']}）",
                *([src_line] if src_line else []),
                f"- **车企原始新需求**：{item['raw_requirement']}",
                f"- **OG-RAG 命中的内部算法本体**：`{', '.join(item['matched_algo_ids']) or '未命中'}`",
                sum_line,
                "",
                "| 内部需求ID | 就绪状态 | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 本条缺失输入 / 阻塞点 |",
                "| :--- | :---: | :--- | :--- | :--- | :--- |",
            ]
        )
        for r in item["internal_requirements"]:
            st = status_map.get(r.get("readiness_status", "READY"), "🟢 可直接立项")
            m_txt = "；".join(
                f"【{m['severity']}】{m['missing_field']}" for m in r.get("missing_items", [])
            ) or "无缺失"
            lines.append(
                f"| `{r['internal_req_id']}` | {st} | {r['module']} | {r['standard_requirement']} | {r['quantified_constraints']} | {m_txt} |"
            )
        lines.append("")
        if item.get("missing_mappings"):
            lines.extend(
                [
                    "### 缺失输入 → 对应内部需求追溯表（可直接发给车企澄清）",
                    "",
                    "| 受影响的内部需求ID | 对应内部模块 | 严重度 | 外部缺失项 | 工程影响 | 建议向车企澄清的话术 |",
                    "| :--- | :--- | :---: | :--- | :--- | :--- |",
                ]
            )
            for m in item["missing_mappings"]:
                lines.append(
                    f"| `{m['linked_internal_req_id']}` | {m['linked_module']} | **{m['severity']}** | {m['missing_field']} | {m['impact']} | {m['suggested_question']} |"
                )
            lines.append("")
        if item.get("llm_refined"):
            lines.extend(["### 大模型润色版内部需求", "", item["llm_refined"], ""])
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
                "就绪状态",
                "归属模块",
                "转换后的内部标准需求",
                "量化指标与约束",
                "隐含硬件与喇叭依赖",
                "本条缺失项",
                "建议发给车企的澄清话术",
                "本体溯源",
            ]
        )
        for item in items:
            for r in item["internal_requirements"]:
                m_fields = " | ".join(
                    f"[{m['severity']}] {m['missing_field']}" for m in r.get("missing_items", [])
                )
                m_qs = " | ".join(m["suggested_question"] for m in r.get("missing_items", []))
                w.writerow(
                    [
                        item["input_id"],
                        item["oem"],
                        item["raw_requirement"],
                        r["internal_req_id"],
                        r.get("readiness_status", "READY"),
                        r["module"],
                        r["standard_requirement"],
                        r["quantified_constraints"],
                        r["hardware_dependencies"],
                        m_fields or "无缺失",
                        m_qs,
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
