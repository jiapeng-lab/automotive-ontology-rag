#!/usr/bin/env python3
"""
透明可观察的「三步实体抽取 + 质检闸门 + 单位换算」引擎（零外部依赖）。

设计目标：易用、容易修改、容易观察。
每处理一条外部车企需求，都会完整输出 3 个可透视阶段的轨迹：
- Stage 1 (Extraction & Evidence Gate):
  • 原子子句拆解 (clauses)
  • 现状 (as_is_hardware) vs 目标 (to_be_targets) 分离抽取
  • 物理单位自动归一化 (s->ms, kHz->Hz, kW->W, GB->MB)
  • 防幻觉原文证据校验 (evidence_span in raw_text)
- Stage 2 (OG-RAG Hypergraph Retrieval Trace):
  • 每个子句的双通道召回轨迹与命中的完整内部超边
- Stage 3 (Slot Diff & Missing Mapping):
  • 槽位比对、红黄绿就绪度、缺失项精确挂钩到对应内部需求 ID
"""

from __future__ import annotations

import re
from typing import Any

from llm_client import OpenAICompatClient


def normalize_unit(value: float, unit: str) -> tuple[float, str, str | None]:
    """轻量物理单位换算器：统一到本体标准单位 (ms / Hz / W / MB / dB)"""
    u = unit.strip()
    ul = u.lower()
    if ul == "s":
        new_v = round(value * 1000.0, 4)
        return new_v, "ms", f"{value}{u} -> {new_v}ms"
    if ul == "khz":
        new_v = round(value * 1000.0, 4)
        return new_v, "Hz", f"{value}{u} -> {new_v}Hz"
    if ul == "kw":
        new_v = round(value * 1000.0, 4)
        return new_v, "W", f"{value}{u} -> {new_v}W"
    if ul == "kb":
        new_v = round(value / 1024.0, 4)
        return new_v, "MB", f"{value}{u} -> {new_v}MB"
    if ul == "gb":
        new_v = round(value * 1024.0, 4)
        return new_v, "MB", f"{value}{u} -> {new_v}MB"
    return value, u, None


def verify_evidence_span(raw_text: str, evidence: str) -> bool:
    """防幻觉质检闸门：核验抽取证据是否真实出现在车企原文中（忽略空格差异）"""
    if not evidence or not evidence.strip():
        return False
    norm_raw = re.sub(r"\s+", "", raw_text).lower()
    norm_ev = re.sub(r"\s+", "", evidence).lower()
    return norm_ev in norm_raw


def extract_structured_local(raw_text: str) -> dict[str, Any]:
    """零 API 离线确定性抽取：分离 As-Is 现状与 To-Be 目标，并附带原文 evidence_span 与单位换算记录"""
    clauses = [
        p.strip()
        for p in re.split(r"[，,。；;！!？?\n]|(?:同时|并且|且|以及|另外|但是|但)", raw_text)
        if len(p.strip()) >= 4
    ] or [raw_text.strip()]

    as_is_hardware: list[dict[str, Any]] = []
    to_be_targets: list[dict[str, Any]] = []
    unit_logs: list[str] = []
    clues: dict[str, Any] = {}

    # 1) 目标降噪量 (To-Be)
    m_db = re.search(r"(>=|≥|达到|至少)?\s*(\d+(?:\.\d+)?)\s*dB", raw_text, re.I)
    if m_db:
        val = float(m_db.group(2))
        clues["target_db"] = val
        to_be_targets.append(
            {
                "metric": "rnc_noise_reduction",
                "operator": ">=",
                "value": val,
                "unit": "dB",
                "condition": "30-300Hz 粗糙路面" if "30-300" in raw_text or "胎噪" in raw_text or "路噪" in raw_text else "未指定工况",
                "evidence_span": m_db.group(0).strip(),
            }
        )

    # 2) 延迟数值检测（支持 s -> ms 自动换算）
    m_lat = re.search(r"(<=|≤|小于|不超过)?\s*(\d+(?:\.\d+)?)\s*(ms|s)\b", raw_text, re.I)
    if m_lat:
        raw_v, raw_u = float(m_lat.group(2)), m_lat.group(3)
        norm_v, norm_u, log_str = normalize_unit(raw_v, raw_u)
        if log_str:
            unit_logs.append(log_str)
        clues["latency_ms"] = norm_v
        to_be_targets.append(
            {
                "metric": "a2b_or_signal_latency",
                "operator": "<=",
                "value": norm_v,
                "unit": norm_u,
                "condition": "总线/环路延迟",
                "evidence_span": m_lat.group(0).strip(),
            }
        )

    # 3) 频率下潜/频段检测（支持 kHz -> Hz 自动换算）
    m_hz = re.search(r"(\d+(?:\.\d+)?)\s*(kHz|Hz)\b", raw_text, re.I)
    if m_hz:
        raw_v, raw_u = float(m_hz.group(1)), m_hz.group(2)
        norm_v, norm_u, log_str = normalize_unit(raw_v, raw_u)
        if log_str:
            unit_logs.append(log_str)

    # 4) 功放通道数 (As-Is)
    m_ch = re.search(r"(\d+)\s*(?:路|通道|ch)\s*功放|功放\D{0,6}(\d+)\s*(?:路|通道|ch)", raw_text, re.I)
    if m_ch:
        val = int(m_ch.group(1) or m_ch.group(2))
        clues["amp_channels"] = val
        as_is_hardware.append(
            {
                "entity_type": "PlatformResource",
                "name": "amp_independent_channels",
                "value": val,
                "unit": "ch",
                "state": "PROVIDED",
                "evidence_span": m_ch.group(0).strip(),
            }
        )

    # 5) 底盘加速度计数量 (As-Is)
    m_acc = re.search(r"(\d+)\s*[颗个只]\D{0,6}加速度计", raw_text)
    if m_acc:
        val = int(m_acc.group(1))
        clues["accelerometers"] = val
        as_is_hardware.append(
            {
                "entity_type": "Sensor",
                "name": "chassis_accelerometers",
                "value": val,
                "unit": "pcs",
                "state": "PROVIDED",
                "evidence_span": m_acc.group(0).strip(),
            }
        )

    # 6) 顶棚天空喇叭四态检测 (ABSENT)
    m_roof = re.search(r"(不打算|不|无|没|取消)\S{0,10}(顶棚|天空喇叭|天空声道)", raw_text)
    if m_roof:
        clues["no_roof_speaker"] = True
        as_is_hardware.append(
            {
                "entity_type": "Speaker",
                "name": "ROOF_HEIGHT",
                "value": 0,
                "unit": "pcs",
                "state": "ABSENT",
                "evidence_span": m_roof.group(0).strip(),
            }
        )

    # 7) 头枕声区诉求检测
    m_dual = re.search(r"主副驾\S{0,6}(双区|独立|互不打扰|互不串扰)|双区独立", raw_text)
    if m_dual:
        clues["dual_zone_requested"] = True
        to_be_targets.append(
            {
                "metric": "audio_zone_scope",
                "operator": "enum",
                "value": "DUAL_FRONT_ZONE",
                "unit": "",
                "condition": "主副驾独立隔离",
                "evidence_span": m_dual.group(0).strip(),
            }
        )
    else:
        m_drv = re.search(r"(仅主驾|主驾\S{0,4}头枕)", raw_text)
        if m_drv:
            clues["driver_only_headrest"] = True
            as_is_hardware.append(
                {
                    "entity_type": "Speaker",
                    "name": "HEADREST_DRIVER",
                    "value": 2,
                    "unit": "pcs",
                    "state": "PROVIDED",
                    "evidence_span": m_drv.group(0).strip(),
                }
            )

    # 过防幻觉证据闸门
    for item in as_is_hardware:
        item["evidence_verified"] = verify_evidence_span(raw_text, item.get("evidence_span", ""))
    for item in to_be_targets:
        item["evidence_verified"] = verify_evidence_span(raw_text, item.get("evidence_span", ""))

    return {
        "extractor_mode": "本地确定性规则抽取 (零 API)",
        "clauses": clauses,
        "as_is_hardware": as_is_hardware,
        "to_be_targets": to_be_targets,
        "unit_normalizations": unit_logs,
        "rejected_hallucinations": [],
        "clues": clues,
        "candidate_algo_ids": [],
    }


def extract_observable_stage1(
    raw_text: str,
    client: OpenAICompatClient,
    algo_db: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """
    可观察的阶段 1 统一入口：
    - 先跑本地确定性抽取作为安全底座；
    - 若启用大模型，要求按「As-Is 现状 + To-Be 目标 + evidence_span」结构化抽取，
      并通过 verify_evidence_span() 拦截原文中找不到的幻觉条目！
    """
    base = extract_structured_local(raw_text)
    if not client.enabled:
        return base

    algo_brief = "\n".join(
        f"- {a['algo_id']}: {a['standard_name']}（别名: {', '.join(a['oem_aliases'])}）"
        for a in algo_db.values()
    )
    sys_prompt = (
        "你是汽车需求实体抽取专家。请严格按以下 JSON 结构抽取车企原文，区分「现状(as_is_hardware)」与「目标(to_be_targets)」。"
        "铁律：每个条目必须提供逐字摘自原文的 evidence_span；原文未提及的硬件与数字严禁编造！\n"
        "{\n"
        '  "sub_intents": ["拆解后的原子需求子句"],\n'
        '  "candidate_algo_ids": ["匹配到的 algo_id"],\n'
        '  "as_is_hardware": [{"entity_type": "Speaker/Sensor/PlatformResource", "name": "标准名", "value": 数字或null, "unit": "单位", "state": "PROVIDED/ABSENT/OPTIONAL", "evidence_span": "原文片段"}],\n'
        '  "to_be_targets": [{"metric": "指标名", "operator": ">=/<=/enum", "value": 值, "unit": "单位", "condition": "工况", "evidence_span": "原文片段"}]\n'
        "}"
    )
    user_prompt = f"【内部标准算法清单】\n{algo_brief}\n\n【车企原始需求】\n{raw_text}"
    try:
        llm_data = client.chat_json(sys_prompt, user_prompt)
    except Exception as exc:
        base["extractor_mode"] = f"LLM 抽取异常，已自动回退本地抽取 ({exc})"
        return base

    base["extractor_mode"] = f"LLM 结构化抽取 + 原文证据质检闸门 ({client.model})"
    if llm_data.get("sub_intents"):
        base["clauses"] = llm_data["sub_intents"]
    if isinstance(llm_data.get("candidate_algo_ids"), list):
        base["candidate_algo_ids"] = [
            aid for aid in llm_data["candidate_algo_ids"] if aid in algo_db
        ]

    # 对 LLM 抽出的每条现状/目标逐条过「原文证据闸门」+ 单位归一化
    existing_spans = {
        x.get("evidence_span", "") for x in base["as_is_hardware"] + base["to_be_targets"]
    }
    for hw in llm_data.get("as_is_hardware", []) or []:
        ev = str(hw.get("evidence_span", ""))
        ok = verify_evidence_span(raw_text, ev)
        hw["evidence_verified"] = ok
        if not ok:
            base["rejected_hallucinations"].append({"type": "as_is_hardware", "item": hw, "reason": "evidence_span 未在原文中找到"})
            continue
        if isinstance(hw.get("value"), (int, float)) and hw.get("unit"):
            nv, nu, log_s = normalize_unit(float(hw["value"]), str(hw["unit"]))
            hw["value"], hw["unit"] = nv, nu
            if log_s:
                base["unit_normalizations"].append(log_s)
        if ev not in existing_spans:
            base["as_is_hardware"].append(hw)
            existing_spans.add(ev)

    for tg in llm_data.get("to_be_targets", []) or []:
        ev = str(tg.get("evidence_span", ""))
        ok = verify_evidence_span(raw_text, ev)
        tg["evidence_verified"] = ok
        if not ok:
            base["rejected_hallucinations"].append({"type": "to_be_targets", "item": tg, "reason": "evidence_span 未在原文中找到"})
            continue
        if isinstance(tg.get("value"), (int, float)) and tg.get("unit"):
            nv, nu, log_s = normalize_unit(float(tg["value"]), str(tg["unit"]))
            tg["value"], tg["unit"] = nv, nu
            if log_s:
                base["unit_normalizations"].append(log_s)
        if ev not in existing_spans:
            base["to_be_targets"].append(tg)
            existing_spans.add(ev)

    return base
