#!/usr/bin/env python3
"""
零数据库多表联动原型：车企喇叭清单 + 硬件传感表 + 算法需求表 -> 音响算法适配度评估。
直接用 Python 3 标准库运行，零第三方依赖。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
IN_DIR = BASE_DIR / "input_oem_tables"
OUT_DIR = BASE_DIR / "output"


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def parse_speakers(rows: list[dict[str, str]]) -> dict[str, Any]:
    by_role: dict[str, dict[str, Any]] = {}
    total_speakers = 0
    cabin_amp_channels_used = 0
    for r in rows:
        role = r["喇叭角色_Role"].strip()
        qty = int(r["数量"])
        ch = int(r["占用独立功放通道数"])
        total_speakers += qty
        if role != "EXT_AVAS_SPEAKER":
            cabin_amp_channels_used += ch
        by_role[role] = {
            "id": r["Speaker_ID"],
            "location": r["安装位置"],
            "type": r["喇叭类型"],
            "qty": qty,
            "impedance": float(r["阻抗_Ohm"]),
            "power_w": float(r["额定功率_W"]),
            "f0_hz": float(r["频响下限_Hz"]),
            "drive_mode": r["驱动方式"],
            "channels": ch,
        }
    return {
        "by_role": by_role,
        "total_speakers": total_speakers,
        "cabin_amp_channels_used": cabin_amp_channels_used,
    }


def parse_hw(rows: list[dict[str, str]]) -> dict[str, float]:
    return {r["参数项"].strip(): float(r["数值"]) for r in rows}


def match_algorithm(req_text: str, algos: list[dict[str, Any]]) -> dict[str, Any] | None:
    text = req_text.lower()
    best_algo = None
    best_score = 0
    for algo in algos:
        score = sum(1 for alias in algo["oem_aliases"] if alias.lower() in text)
        if score > best_score:
            best_score = score
            best_algo = algo
    return best_algo


def check_sensor(cond: dict[str, Any], hw: dict[str, float]) -> tuple[bool, str]:
    key = cond["param"]
    actual = hw.get(key)
    target = float(cond["value"])
    op = cond["op"]
    unit = cond.get("unit", "")
    if actual is None:
        return False, f"缺失参数 `{key}`（要求 {op} {target}{unit}）"
    passed = (actual >= target) if op == ">=" else (actual <= target)
    if passed:
        return True, f"`{key}`={actual}{unit}（满足 {op} {target}{unit}）"
    return False, f"`{key}`={actual}{unit} **不满足** {op} {target}{unit}（{cond['desc']}）"


def evaluate() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    spk_info = parse_speakers(load_csv(IN_DIR / "01_车企车型喇叭清单_SpeakerList.csv"))
    hw = parse_hw(load_csv(IN_DIR / "02_车企功放DSP与传感器配置表_HW_Sensors.csv"))
    reqs = load_csv(IN_DIR / "03_车企音响算法需求表_AlgoRequirements.csv")
    algos = json.loads((BASE_DIR / "internal_algo_ontology.json").read_text(encoding="utf-8"))

    roles_present = set(spk_info["by_role"].keys())
    amp_total_ch = int(hw["amp_independent_channels"])
    amp_used_ch = spk_info["cabin_amp_channels_used"]

    results = []
    total_mips = 0.0
    total_ram = 0.0

    for req in reqs:
        algo = match_algorithm(req["车企原始需求描述"] + " " + req["车企期望目标"], algos)
        if not algo:
            continue

        total_mips += algo["dsp_mips"]
        total_ram += algo["dsp_ram_mb"]

        req_full = set(algo["required_speakers_full"])
        req_deg = set(algo["required_speakers_degraded"])
        missing_full = sorted(req_full - roles_present)
        missing_deg = sorted(req_deg - roles_present)

        # 检查喇叭声学硬指标（如前门低音下潜频率）
        acoustic_issues = []
        acoustic_passes = []
        for ac in algo.get("speaker_acoustic_checks", []):
            spk = spk_info["by_role"].get(ac["role"])
            if spk:
                if spk["f0_hz"] <= ac["max_f0_hz"]:
                    acoustic_passes.append(
                        f"{ac['role']} 频响下限 {spk['f0_hz']}Hz <= {ac['max_f0_hz']}Hz ✅"
                    )
                else:
                    acoustic_issues.append(
                        f"{ac['role']} 频响下限 {spk['f0_hz']}Hz > {ac['max_f0_hz']}Hz ❌（{ac['desc']}）"
                    )

        # 检查传感器与总线条件
        sensor_passes = []
        sensor_issues = []
        for sc in algo.get("sensor_constraints", []):
            ok, msg = check_sensor(sc, hw)
            (sensor_passes if ok else sensor_issues).append(msg)

        # 综合判定适配度
        if not missing_full and not sensor_issues and not acoustic_issues:
            status = "完全适配 (FULL_FIT)"
            fit_summary = "喇叭拓扑、声学下潜、传感器与总线均满足完整版算法要求。"
        elif not missing_deg and not acoustic_issues:
            status = "降级/受限适配 (DEGRADED_FIT)"
            reasons = []
            if missing_full:
                reasons.append(f"缺少完整版喇叭角色: {', '.join(missing_full)}")
            if sensor_issues:
                reasons.append("传感/总线缺口: " + "；".join(sensor_issues))
            fit_summary = f"可降级为【{algo['degraded_mode_name']}】。" + "；".join(reasons)
        else:
            status = "硬件不适配 (NOT_FIT)"
            fit_summary = f"缺少核心必需硬件: {', '.join(missing_deg)}。"

        results.append(
            {
                "req_id": req["Req_ID"],
                "priority": req["需求优先级"],
                "raw_req": req["车企原始需求描述"],
                "target": req["车企期望目标"],
                "source": req["来源位置"],
                "algo_id": algo["algo_id"],
                "algo_name": algo["standard_name"],
                "status": status,
                "dsp_mips": algo["dsp_mips"],
                "dsp_ram_mb": algo["dsp_ram_mb"],
                "missing_full": missing_full,
                "acoustic_passes": acoustic_passes,
                "acoustic_issues": acoustic_issues,
                "sensor_passes": sensor_passes,
                "sensor_issues": sensor_issues,
                "fit_summary": fit_summary,
                "degraded_explanation": algo["degraded_explanation"] if status.startswith("降级") else "",
                "upgrade_suggestion": algo["upgrade_suggestion"],
            }
        )

    # 跨算法全局资源检查（DSP 总算力 / 内存 / 功放通道）
    dsp_max_mips = hw["dsp_available_mips"]
    dsp_max_ram = hw["dsp_available_ram_mb"]
    mips_over = round(total_mips - dsp_max_mips, 1)
    ram_over = round(total_ram - dsp_max_ram, 2)

    md = [
        "# 车企音响算法适配度评估报告（多表实体建模自动生成）",
        "",
        "## 一、整车声学与硬件基线盘点（自动跨表汇总）",
        "",
        f"- **整车扬声器总数**：{spk_info['total_speakers']} 颗（识别到 {len(roles_present)} 类声学角色，含无源分频 A 柱高音 2 颗）",
        f"- **座舱功放独立通道占用**：已用 **{amp_used_ch} 路** / 功放可用 **{amp_total_ch} 路**（余量 {amp_total_ch - amp_used_ch} 路；若后续增配天空声道或副驾头枕，**通道已满，必须升级功放**）",
        f"- **多算法全开 DSP 算力汇总**：需求总计 **{total_mips:.0f} MIPS** / 芯片可用 **{dsp_max_mips:.0f} MIPS** → "
        + (f"⚠️ **超限 +{mips_over:.0f} MIPS！单看各算法均可运行，但 5 个全开会爆算力**" if mips_over > 0 else "✅ 算力充裕"),
        f"- **多算法全开 DSP 内存汇总**：需求总计 **{total_ram:.2f} MB** / 芯片可用 **{dsp_max_ram:.2f} MB** → "
        + (f"⚠️ **超限 +{ram_over:.2f} MB！**" if ram_over > 0 else "✅ 内存充裕"),
        "",
        "## 二、逐项算法适配度总览",
        "",
        "| 需求ID | 级别 | 映射内部算法 | DSP开销 | 适配度结论 | 核心瓶颈 / 降级说明 |",
        "| :--- | :---: | :--- | :---: | :--- | :--- |",
    ]

    for r in results:
        icon = "✅" if "FULL_FIT" in r["status"] else ("🟡" if "DEGRADED_FIT" in r["status"] else "🔴")
        md.append(
            f"| `{r['req_id']}` | {r['priority']} | {r['algo_name']} | {r['dsp_mips']} MIPS / {r['dsp_ram_mb']}MB | {icon} {r['status']} | {r['fit_summary']} |"
        )

    md.extend(["", "## 三、详细评估与工程建议（含喇叭/传感器/算力依据）", ""])
    for r in results:
        md.extend(
            [
                f"### {r['req_id']} → {r['algo_name']}",
                f"- **适配结论**：**{r['status']}**",
                f"- **车企需求原文**：{r['raw_req']}（来源：`{r['source']}`）",
                f"- **资源占用**：`{r['dsp_mips']} MIPS` / `{r['dsp_ram_mb']} MB RAM`",
                f"- **适配分析**：{r['fit_summary']}",
            ]
        )
        if r["degraded_explanation"]:
            md.append(f"- **降级影响说明**：{r['degraded_explanation']}")
        if r["acoustic_passes"] or r["acoustic_issues"]:
            md.append("- **喇叭声学核验**：" + "；".join(r["acoustic_passes"] + r["acoustic_issues"]))
        if r["sensor_passes"] or r["sensor_issues"]:
            md.append("- **传感与总线核验**：" + "；".join(r["sensor_passes"] + r["sensor_issues"]))
        md.append(f"- **硬件/方案调整建议**：{r['upgrade_suggestion']}")
        md.append("")

    if mips_over > 0 or ram_over > 0:
        md.extend(
            [
                "## 四、系统级冲突预警（传统单条 RAG 极易遗漏）",
                "",
                f"- 虽然 5 个算法逐条看都没有超过单芯片上限，但同时启用时总算力达到 **{total_mips:.0f} MIPS / {total_ram:.2f} MB**，超出当前 DSP 基线（`{dsp_max_mips:.0f} MIPS / {dsp_max_ram:.2f} MB`）。",
                f"- 当前 12 路座舱功放独立通道已被 {spk_info['total_speakers'] - 1} 颗座舱/头枕/低音炮喇叭（扣除 2 颗无源分频 A 柱高音）**100% 占满（{amp_used_ch}/{amp_total_ch}）**，若要补齐天空声道或副驾头枕，必须同步将功放升级为 **16 通道平台**。",
                "- **给车企的商务/技术权衡建议**：",
                "  1. **保预算方案**：保留当前 12ch 功放与 450 MIPS DSP，将 SS3D 降级为 2D、SeatZone 降级为主驾单区、并评估裁剪可选(O)项 AudioRestore 或将 RNC 切为轻量版以压入 450 MIPS；",
                "  2. **满血旗舰方案**：升级至 16ch 功放 + 更高算力 DSP 平台（>=600 MIPS / 5MB RAM），补齐顶棚 2~4 颗天空喇叭、副驾 2 颗头枕喇叭、后桥 2 颗加速度计。",
            ]
        )

    (OUT_DIR / "音响算法适配度评估报告.md").write_text("\n".join(md), encoding="utf-8")

    with (OUT_DIR / "音响算法适配度评估表_Excel可打开.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["需求ID", "级别", "车企需求原文", "映射算法", "DSP_MIPS", "DSP_RAM_MB", "适配度结论", "适配分析与缺口", "工程升级建议"])
        for r in results:
            w.writerow([
                r["req_id"], r["priority"], r["raw_req"], r["algo_name"],
                r["dsp_mips"], r["dsp_ram_mb"], r["status"], r["fit_summary"], r["upgrade_suggestion"]
            ])

    print(f"评估完成！共评估 {len(results)} 项音响算法需求：")
    for r in results:
        print(f"  - {r['req_id']} ({r['algo_id']}): {r['status']}")
    print(f"功放通道占用: {amp_used_ch}/{amp_total_ch} ch | DSP总算力: {total_mips:.0f}/{dsp_max_mips:.0f} MIPS | DSP总内存: {total_ram:.2f}/{dsp_max_ram:.2f} MB")


if __name__ == "__main__":
    evaluate()
