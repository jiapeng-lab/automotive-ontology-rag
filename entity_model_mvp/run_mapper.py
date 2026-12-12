#!/usr/bin/env python3
"""
零数据库、基于实体模型的「车企需求 -> 内部产品规格」映射演示引擎（纯标准库，无需安装依赖）。

核心流程：
1. 读取本地结构化实体文件（concepts.json / internal_product_specs.json / oem_requirements_sample.json）
2. 术语归一（Entity Grounding）：用标准概念与车企别名词典将原始需求映射到 CanonicalConcept
3. 精准超边召回 + 版本隔离：只检索 status == "active" 的有效规格，自动过滤 deprecated 旧版本
4. 确定性规则核验：对 >= / <= / range / enum / boolean 指标直接算达标或 Gap，不靠 LLM 猜数字
5. 隐含依赖展开：沿着 depends_on 补齐前置模块规格与定制提示
6. 输出清晰的结构化评审报告（Markdown）与合规矩阵（UTF-8 BOM CSV，Excel 可直接打开）
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from ontology.schema import (
    CanonicalConcept,
    ConstraintCheckResult,
    InternalSpec,
    MappingReportItem,
    MetricConstraint,
    OEMRequirement,
    SourceRef,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "output"


def load_concepts(path: Path) -> dict[str, CanonicalConcept]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {item["concept_id"]: CanonicalConcept(**item) for item in raw}


def load_specs(path: Path) -> dict[str, InternalSpec]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    specs: dict[str, InternalSpec] = {}
    for item in raw:
        item["capabilities"] = [MetricConstraint(**c) for c in item.get("capabilities", [])]
        item["source_ref"] = SourceRef(**item["source_ref"])
        spec = InternalSpec(**item)
        specs[spec.spec_id] = spec
    return specs


def load_requirements(path: Path) -> list[OEMRequirement]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    reqs: list[OEMRequirement] = []
    for item in raw:
        item["constraints"] = [MetricConstraint(**c) for c in item.get("constraints", [])]
        item["source_ref"] = SourceRef(**item["source_ref"])
        reqs.append(OEMRequirement(**item))
    return reqs


def ground_concepts(
    req: OEMRequirement,
    concepts: dict[str, CanonicalConcept],
) -> list[str]:
    """将车企需求原文 + 指标名归一到标准概念 ID"""
    if req.mapped_concepts:
        return list(req.mapped_concepts)

    haystack = (
        req.raw_text
        + " "
        + " ".join(
            f"{c.metric_name} {c.condition or ''} {c.standard_ref or ''}"
            for c in req.constraints
        )
    ).lower()

    scored: list[tuple[int, str]] = []
    for cid, concept in concepts.items():
        score = 0
        if concept.standard_name.lower() in haystack:
            score += 3
        for alias in concept.oem_aliases:
            if alias.lower() in haystack:
                score += 2
        if score > 0:
            scored.append((score, cid))

    scored.sort(key=lambda x: (-x[0], x[1]))
    # 取最高分或与最高分接近的概念，避免无关概念干扰
    if not scored:
        return []
    top_score = scored[0][0]
    return [cid for s, cid in scored if s >= max(2, top_score - 2)]


def format_expr(c: MetricConstraint) -> str:
    unit = f" {c.unit}" if c.unit else ""
    if c.operator == "range":
        lo, hi = c.value
        base = f"[{lo}, {hi}]{unit}"
    elif c.operator == "enum":
        val = "/".join(c.value) if isinstance(c.value, list) else str(c.value)
        base = val
    elif c.operator == "boolean":
        base = "支持" if c.value else "不支持"
    else:
        base = f"{c.operator} {c.value}{unit}"
    return f"{base}（工况: {c.condition}）" if c.condition else base


def check_constraint(
    req_c: MetricConstraint,
    spec_cap: MetricConstraint | None,
) -> ConstraintCheckResult:
    """确定性数值/区间/枚举/布尔核验"""
    req_expr = format_expr(req_c)
    if spec_cap is None:
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr="基线规格未定义该指标",
            passed=False,
            status="MISSING_IN_SPEC",
            detail="内部规格缺少该指标条目，需研发人工确认。",
        )

    spec_expr = format_expr(spec_cap)
    op = req_c.operator

    if op == ">=":
        # 要求 >= X，内部能力标称 >= Y（即最高可满足到 Y）
        req_val, spec_val = float(req_c.value), float(spec_cap.value)
        if spec_val >= req_val:
            return ConstraintCheckResult(
                metric_name=req_c.metric_name,
                req_expr=req_expr,
                spec_expr=spec_expr,
                passed=True,
                status="PASS",
                detail=f"满足：基线能力 {spec_val} >= 需求下限 {req_val}。",
            )
        gap = round(req_val - spec_val, 4)
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr=spec_expr,
            passed=False,
            status="GAP",
            detail=f"存在 Gap：需求要求 >= {req_val}，当前基线仅 {spec_val}（差值 {gap} {req_c.unit or ''}）。",
        )

    if op == "<=":
        # 要求 <= X（如失真、延迟、最低启动压降、迭代周期），内部规格能力需 <= 需求上限
        req_val, spec_val = float(req_c.value), float(spec_cap.value)
        if spec_val <= req_val:
            return ConstraintCheckResult(
                metric_name=req_c.metric_name,
                req_expr=req_expr,
                spec_expr=spec_expr,
                passed=True,
                status="PASS",
                detail=f"满足：基线能力 {spec_val} <= 需求上限 {req_val}。",
            )
        gap = round(spec_val - req_val, 4)
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr=spec_expr,
            passed=False,
            status="GAP",
            detail=f"存在 Gap：需求要求 <= {req_val}，当前基线为 {spec_val}（超出 {gap} {req_c.unit or ''}）。",
        )

    if op == "range":
        r_lo, r_hi = float(req_c.value[0]), float(req_c.value[1])
        s_lo, s_hi = float(spec_cap.value[0]), float(spec_cap.value[1])
        if s_lo <= r_lo and s_hi >= r_hi:
            return ConstraintCheckResult(
                metric_name=req_c.metric_name,
                req_expr=req_expr,
                spec_expr=spec_expr,
                passed=True,
                status="PASS",
                detail=f"满足：基线范围 [{s_lo}, {s_hi}] 完全覆盖需求 [{r_lo}, {r_hi}]。",
            )
        diffs: list[str] = []
        if s_lo > r_lo:
            diffs.append(f"下限不足（需 {r_lo}，基线 {s_lo}）")
        if s_hi < r_hi:
            diffs.append(f"上限不足（需 {r_hi}，基线 {s_hi}）")
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr=spec_expr,
            passed=False,
            status="GAP",
            detail="存在 Gap：" + "；".join(diffs) + "。",
        )

    if op == "enum":
        supported = spec_cap.value if isinstance(spec_cap.value, list) else [spec_cap.value]
        if req_c.value in supported:
            return ConstraintCheckResult(
                metric_name=req_c.metric_name,
                req_expr=req_expr,
                spec_expr=spec_expr,
                passed=True,
                status="PASS",
                detail=f"满足：基线支持 {req_c.value}。",
            )
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr=spec_expr,
            passed=False,
            status="GAP",
            detail=f"存在 Gap：需求要求 {req_c.value}，基线仅支持 {supported}。",
        )

    if op == "boolean":
        if bool(spec_cap.value) == bool(req_c.value):
            return ConstraintCheckResult(
                metric_name=req_c.metric_name,
                req_expr=req_expr,
                spec_expr=spec_expr,
                passed=True,
                status="PASS",
                detail="满足：基线能力匹配。",
            )
        return ConstraintCheckResult(
            metric_name=req_c.metric_name,
            req_expr=req_expr,
            spec_expr=spec_expr,
            passed=False,
            status="GAP",
            detail="存在 Gap：基线不支持该特性。",
        )

    return ConstraintCheckResult(
        metric_name=req_c.metric_name,
        req_expr=req_expr,
        spec_expr=spec_expr,
        passed=False,
        status="CONDITIONAL",
        detail="未定义比较符，需人工复核。",
    )


def map_single_requirement(
    req: OEMRequirement,
    concepts: dict[str, CanonicalConcept],
    specs: dict[str, InternalSpec],
) -> MappingReportItem:
    concept_ids = ground_concepts(req, concepts)
    concept_names = [f"{cid}({concepts[cid].standard_name})" for cid in concept_ids]

    # 只召回 status == active 的规格（双时态版本隔离，自动排除 deprecated）
    candidates = [
        s
        for s in specs.values()
        if s.status == "active" and any(cid in s.implements_concepts for cid in concept_ids)
    ]

    # 按指标重合度对候选规格排序，挑出最精准匹配的规格（OG-RAG 最小精准超边思想）
    req_metrics = {c.metric_name for c in req.constraints}
    scored_specs: list[tuple[int, InternalSpec]] = []
    for s in candidates:
        spec_metrics = {c.metric_name for c in s.capabilities}
        overlap = len(req_metrics & spec_metrics)
        scored_specs.append((overlap, s))
    scored_specs.sort(key=lambda x: (-x[0], x[1].spec_id))

    if scored_specs and scored_specs[0][0] > 0:
        best_overlap = scored_specs[0][0]
        matched_specs = [s for ov, s in scored_specs if ov == best_overlap]
    else:
        matched_specs = [s for _, s in scored_specs[:2]]

    # 汇总命中规格的能力槽位进行确定性规则核验
    cap_index: dict[str, MetricConstraint] = {}
    for s in matched_specs:
        for cap in s.capabilities:
            cap_index.setdefault(cap.metric_name, cap)

    checks = [check_constraint(rc, cap_index.get(rc.metric_name)) for rc in req.constraints]

    # 展开隐含依赖（depends_on / conflicts_with）
    dep_alerts: list[str] = []
    seen_deps: set[str] = set()
    for s in matched_specs:
        for dep_id in s.depends_on:
            if dep_id in specs and dep_id not in seen_deps:
                seen_deps.add(dep_id)
                dep = specs[dep_id]
                dep_alerts.append(f"依赖 [{dep.spec_id}] {dep.title}（{dep.platform}）")
        for conf_id in s.conflicts_with:
            if conf_id in specs:
                conf = specs[conf_id]
                dep_alerts.append(f"互斥冲突 [{conf.spec_id}] {conf.title}")

    cust_hints = [
        f"[{s.spec_id}] {s.customization_note}"
        for s in matched_specs
        if s.customization_note
    ]

    # 综合满足度判定
    if not matched_specs:
        status = "NOT_SUPPORTED"
    elif any(c.status == "GAP" for c in checks):
        status = "PARTIAL_GAP"
    elif any(c.status in ("MISSING_IN_SPEC", "CONDITIONAL") for c in checks) or dep_alerts:
        status = "CONDITIONAL_MATCH"
    else:
        status = "FULL_MATCH"

    return MappingReportItem(
        req_id=req.req_id,
        oem=req.oem,
        priority=req.priority,
        raw_text=req.raw_text,
        normalized_concepts=concept_names,
        matched_spec_ids=[s.spec_id for s in matched_specs],
        matched_spec_titles=[f"{s.spec_id} | {s.title} ({s.version})" for s in matched_specs],
        match_status=status,
        constraint_checks=checks,
        dependency_alerts=dep_alerts,
        customization_hints=cust_hints,
        spec_sources=[
            f"{s.spec_id}: {s.source_ref.document} ({s.source_ref.version}, {s.source_ref.location})"
            for s in matched_specs
        ],
        req_source=f"{req.source_ref.document} ({req.source_ref.version}, {req.source_ref.location})",
    )


def render_markdown(results: list[MappingReportItem]) -> str:
    status_badge = {
        "FULL_MATCH": "✅ 完全满足 (FULL_MATCH)",
        "CONDITIONAL_MATCH": "🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH)",
        "PARTIAL_GAP": "🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP)",
        "NOT_SUPPORTED": "🔴 当前基线不支持 (NOT_SUPPORTED)",
    }

    counts: dict[str, int] = {}
    for r in results:
        counts[r.match_status] = counts.get(r.match_status, 0) + 1

    lines: list[str] = [
        "# 车企需求 → 内部产品规格 实体映射评审报告（自动生成）",
        "",
        "> 本报告由 **零数据库实体映射原型** 基于本地 JSON 实体库确定性生成（自动排除 `deprecated` 旧版本规格）。",
        "",
        "## 一、总体统计",
        "",
        f"- 评审需求总数：**{len(results)}** 条",
        f"- ✅ 完全满足：{counts.get('FULL_MATCH', 0)} 条",
        f"- 🟡 条件满足 / 含依赖提醒：{counts.get('CONDITIONAL_MATCH', 0)} 条",
        f"- 🟠 存在硬指标 Gap：{counts.get('PARTIAL_GAP', 0)} 条",
        f"- 🔴 基线不支持：{counts.get('NOT_SUPPORTED', 0)} 条",
        "",
        "## 二、总览矩阵",
        "",
        "| 需求ID | 来源车企 | 级别 | 归一标准概念 | 命中内部规格 | 判定结论 |",
        "| :--- | :--- | :---: | :--- | :--- | :--- |",
    ]

    for r in results:
        concepts_str = "<br>".join(r.normalized_concepts) or "-"
        specs_str = "<br>".join(r.matched_spec_ids) or "-"
        lines.append(
            f"| `{r.req_id}` | {r.oem} | {r.priority} | {concepts_str} | {specs_str} | {status_badge[r.match_status]} |"
        )

    lines.extend(["", "## 三、逐条详细映射与溯源", ""])

    for r in results:
        lines.extend(
            [
                f"### {r.req_id}（{r.oem} | 强制级别: {r.priority}）",
                f"- **判定结论**：{status_badge[r.match_status]}",
                f"- **车企原文**：{r.raw_text}",
                f"- **需求溯源**：`{r.req_source}`",
                f"- **标准概念归一**：{', '.join(r.normalized_concepts)}",
                f"- **命中内部规格**：{'; '.join(r.matched_spec_titles)}",
                "",
                "| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |",
                "| :--- | :--- | :--- | :---: | :--- |",
            ]
        )
        for c in r.constraint_checks:
            icon = "✅" if c.status == "PASS" else ("⚠️" if c.status == "GAP" else "❓")
            lines.append(
                f"| `{c.metric_name}` | {c.req_expr} | {c.spec_expr} | {icon} {c.status} | {c.detail} |"
            )
        lines.append("")
        if r.dependency_alerts:
            lines.append("- **隐含前置依赖 / 互斥提醒**：")
            for d in r.dependency_alerts:
                lines.append(f"  - {d}")
        if r.customization_hints:
            lines.append("- **工程/定制评估提示**：")
            for h in r.customization_hints:
                lines.append(f"  - {h}")
        lines.append("- **内部规格原文溯源**：")
        for src in r.spec_sources:
            lines.append(f"  - `{src}`")
        lines.append("")

    return "\n".join(lines)


def write_csv(results: list[MappingReportItem], path: Path) -> None:
    """输出 UTF-8 BOM CSV，macOS/Windows Excel 双击直接无乱码打开"""
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "需求ID",
                "来源车企",
                "强制级别",
                "车企需求原文",
                "标准概念归一",
                "命中内部规格ID",
                "满足度结论",
                "指标核验明细",
                "前置依赖提醒",
                "定制与工程建议",
                "内部规格溯源",
            ]
        )
        for r in results:
            check_summary = " | ".join(
                f"[{c.status}] {c.metric_name}: {c.detail}" for c in r.constraint_checks
            )
            writer.writerow(
                [
                    r.req_id,
                    r.oem,
                    r.priority,
                    r.raw_text,
                    "; ".join(r.normalized_concepts),
                    "; ".join(r.matched_spec_ids),
                    r.match_status,
                    check_summary,
                    "; ".join(r.dependency_alerts),
                    "; ".join(r.customization_hints),
                    "; ".join(r.spec_sources),
                ]
            )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    concepts = load_concepts(DATA_DIR / "concepts.json")
    specs = load_specs(DATA_DIR / "internal_product_specs.json")
    reqs = load_requirements(DATA_DIR / "oem_requirements_sample.json")

    results = [map_single_requirement(req, concepts, specs) for req in reqs]

    (OUT_DIR / "mapping_result.json").write_text(
        json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT_DIR / "mapping_report.md").write_text(
        render_markdown(results),
        encoding="utf-8",
    )
    write_csv(results, OUT_DIR / "compliance_matrix.csv")

    print(f"已完成 {len(results)} 条车企需求到内部产品规格的映射转换：")
    for r in results:
        print(f"  - {r.req_id} [{r.match_status}] -> {', '.join(r.matched_spec_ids)}")
    print(f"\n输出文件已生成至: {OUT_DIR}")


if __name__ == "__main__":
    main()
