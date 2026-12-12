#!/usr/bin/env python3
"""
零外部依赖的多结构需求文档导出引擎（纯 Python 3 标准库）。

预置 5 套汽车需求工程常用文档结构模板：
1. sys2_internal         — 内部研发需求单（ASPICE SYS.2，含验证方式、就绪状态与缺失阻塞点）
2. oem_compliance_matrix — 车企投标合规响应矩阵（Compliance Matrix：Compliant / Partial / Deviation）
3. open_points_sheet     — 车企待澄清清单（Open Points：含严重度、受影响内部ID、建议澄清话术、客户回复栏）
4. multi_sheet_by_team   — 跨部门分工多 Sheet 工作簿（自动按软件算法 / 传感总线 / 平台核算 / 待澄清拆分多个 Sheet）
5. doors_reqif           — 汽车行业 DOORS / Polarion 标准 ReqIF 交换结构

支持导出 6 种文件格式：.xlsx（真多Sheet Excel）、.docx（真 Word 表格文档）、.csv、.md、.reqif、.json。
"""

from __future__ import annotations

import csv
import io
import json
import xml.sax.saxutils as sax
import zipfile
from pathlib import Path
from typing import Any

TEMPLATE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "sys2_internal",
        "name": "内部研发需求单 (ASPICE SYS.2)",
        "audience": "算法 / 硬件 / 软件研发立项评审",
        "formats": ["xlsx", "docx", "csv", "md", "json"],
        "default_format": "xlsx",
        "description": "按内部工程条目展开，含就绪状态、量化指标、硬件依赖、验证方法、缺失阻塞点与双向溯源。",
    },
    {
        "id": "oem_compliance_matrix",
        "name": "车企合规响应矩阵 (Compliance Matrix)",
        "audience": "售前 / 商务 / 车企 RFQ 投标回复",
        "formats": ["xlsx", "docx", "csv", "md"],
        "default_format": "xlsx",
        "description": "以车企原始需求为主行，给出 Compliant / Partially Compliant / Deviation 判定、方案说明与升级报价提示。",
    },
    {
        "id": "open_points_sheet",
        "name": "车企待澄清问题清单 (Open Points)",
        "audience": "PM / 系统工程师发给车企的澄清会附件",
        "formats": ["xlsx", "docx", "csv", "md"],
        "default_format": "docx",
        "description": "汇总全部缺失输入与硬件冲突，精确绑定受影响的内部需求 ID，预留「车企回复栏」与「闭环状态」。",
    },
    {
        "id": "multi_sheet_by_team",
        "name": "跨部门分工多 Sheet 工作簿（按专业组拆表）",
        "audience": "系统架构师跨部门派单（算法组/传感总线组/平台核算组）",
        "formats": ["xlsx"],
        "default_format": "xlsx",
        "description": "自动拆分为「总览」「软件算法_DSP」「传感与总线」「平台资源核算」「待澄清清单」5 个 Excel Sheet。",
    },
    {
        "id": "doors_reqif",
        "name": "DOORS / Polarion 标准需求交换 (ReqIF)",
        "audience": "导入公司内部 DOORS / Polarion 需求管理工具",
        "formats": ["reqif"],
        "default_format": "reqif",
        "description": "符合 OMG ReqIF 1.2 XML 结构，保留每条内部需求 ID、模块、就绪状态、缺失项与来源追溯属性。",
    },
]


# =============================================================================
# 1. 将转换结果投影为不同模板的表格数据（Sheet 字典: {sheet_name: [headers, ...rows]}）
# =============================================================================
def _build_sys2_tables(items: list[dict[str, Any]]) -> dict[str, list[list[str]]]:
    s1 = [[
        "内部需求ID", "就绪状态", "归属模块", "标准工程需求描述", "量化指标与DSP约束",
        "硬件与喇叭前置依赖", "建议验证方式", "本条缺失项", "外部需求来源", "本体溯源",
    ]]
    s2 = [[
        "受影响内部需求ID", "对应模块", "严重度", "缺失的外部信息", "工程影响", "建议向车企澄清话术",
    ]]
    status_cn = {"READY": "可直接立项", "MISSING_INFO": "缺信息待澄清", "CONFLICT_GAP": "硬件冲突/需降级"}
    for item in items:
        src = f"{item['input_id']} ({item.get('source_ref', item['oem'])})"
        for r in item.get("internal_requirements", []):
            mod = r["module"]
            verify = (
                "半消声室台架 + 实车主观/客观标定"
                if "算法" in mod
                else ("台架总线抓包 + 硬件接口检查" if "传感" in mod else "DSP 负载剖析 + 通道分配评审")
            )
            m_txt = "；".join(
                f"[{m['severity']}] {m['missing_field']}" for m in r.get("missing_items", [])
            ) or "无缺失"
            s1.append([
                r["internal_req_id"],
                status_cn.get(r.get("readiness_status", "READY"), "可直接立项"),
                mod,
                r["standard_requirement"],
                r["quantified_constraints"],
                r["hardware_dependencies"],
                verify,
                m_txt,
                src,
                r["ontology_source"],
            ])
        for m in item.get("missing_mappings", []):
            s2.append([
                m["linked_internal_req_id"],
                m["linked_module"],
                m["severity"],
                m["missing_field"],
                m["impact"],
                m["suggested_question"],
            ])
    return {"ASPICE_SYS2_内部需求": s1, "缺失项追溯表": s2}


def _build_compliance_tables(items: list[dict[str, Any]]) -> dict[str, list[list[str]]]:
    rows = [[
        "车企需求ID", "车企来源", "外部文件位置", "车企原始需求", "合规响应判定",
        "映射内部算法与方案", "硬件前提与降级/升级说明", "待客户澄清项(Open Points)",
    ]]
    for item in items:
        rs = item.get("readiness_summary", {})
        if not item.get("matched_algo_ids"):
            verdict = "Non-Compliant / 需人工评估"
        elif rs.get("conflict_gap", 0) > 0:
            verdict = "Partially Compliant (Deviation / 需降级或加硬件)"
        elif rs.get("missing_info", 0) > 0:
            verdict = "Compliant with Clarifications (待澄清边界)"
        else:
            verdict = "Fully Compliant (完全满足)"

        sol_lines = [
            f"{r['internal_req_id']}: {r['standard_requirement']} ({r['quantified_constraints']})"
            for r in item.get("internal_requirements", [])
            if "软件算法" in r["module"]
        ]
        notes = [r["engineering_note"] for r in item.get("internal_requirements", []) if r.get("engineering_note")]
        ops = [
            f"[{m['severity']}] {m['missing_field']} -> {m['suggested_question']}"
            for m in item.get("missing_mappings", [])
        ]
        rows.append([
            item["input_id"],
            item["oem"],
            item.get("source_ref", ""),
            item["raw_requirement"],
            verdict,
            "；".join(sol_lines) or "未匹配标准算法",
            "；".join(dict.fromkeys(notes)),
            "；".join(ops) or "无",
        ])
    return {"OEM_Compliance_Matrix": rows}


def _build_open_points_tables(items: list[dict[str, Any]]) -> dict[str, list[list[str]]]:
    rows = [[
        "OP_ID", "严重度", "车企需求ID", "受影响内部需求ID", "负责内部模块",
        "缺失的外部信息", "对内部研发的工程影响", "建议发给车企的澄清问题", "车企回复(待填)", "闭环状态",
    ]]
    idx = 1
    for item in items:
        for m in item.get("missing_mappings", []):
            rows.append([
                f"OP-{idx:03d}",
                m["severity"],
                item["input_id"],
                m["linked_internal_req_id"],
                m["linked_module"],
                m["missing_field"],
                m["impact"],
                m["suggested_question"],
                "",
                "Open",
            ])
            idx += 1
    if len(rows) == 1:
        rows.append(["-", "-", "-", "-", "-", "当前批次无缺失项，全部输入完备", "-", "-", "-", "Closed"])
    return {"Open_Points_澄清清单": rows}


def _build_multi_sheet_by_team(items: list[dict[str, Any]]) -> dict[str, list[list[str]]]:
    overview = [["车企需求ID", "来源", "命中算法", "拆解内部条目数", "就绪", "缺信息", "硬件冲突", "缺失项总数"]]
    algo_sheet = [["内部需求ID", "就绪状态", "标准算法需求", "量化与DSP约束", "喇叭拓扑依赖", "本条缺失项", "本体溯源"]]
    sensor_sheet = [["内部需求ID", "就绪状态", "传感与总线前置需求", "硬约束指标", "协作团队", "本条缺失项"]]
    sys_sheet = [["内部需求ID", "就绪状态", "系统资源核算要求", "合计DSP/RAM预算", "功放与平台说明", "本条缺失项"]]

    for item in items:
        rs = item.get("readiness_summary", {})
        overview.append([
            item["input_id"],
            item.get("source_ref", item["oem"]),
            ", ".join(item.get("matched_algo_ids", [])),
            str(rs.get("total_internal_reqs", 0)),
            str(rs.get("ready", 0)),
            str(rs.get("missing_info", 0)),
            str(rs.get("conflict_gap", 0)),
            str(rs.get("total_missing_items", 0)),
        ])
        for r in item.get("internal_requirements", []):
            m_txt = "；".join(f"[{m['severity']}] {m['missing_field']}" for m in r.get("missing_items", [])) or "无"
            st = r.get("readiness_status", "READY")
            if "软件算法" in r["module"]:
                algo_sheet.append([
                    r["internal_req_id"], st, r["standard_requirement"],
                    r["quantified_constraints"], r["hardware_dependencies"], m_txt, r["ontology_source"],
                ])
            elif "传感" in r["module"]:
                sensor_sheet.append([
                    r["internal_req_id"], st, r["standard_requirement"],
                    r["quantified_constraints"], r["hardware_dependencies"], m_txt,
                ])
            else:
                sys_sheet.append([
                    r["internal_req_id"], st, r["standard_requirement"],
                    r["quantified_constraints"], r["hardware_dependencies"], m_txt,
                ])

    op_tables = _build_open_points_tables(items)
    return {
        "01_项目总览": overview,
        "02_软件算法组_DSP": algo_sheet,
        "03_传感与总线组": sensor_sheet,
        "04_系统平台核算组": sys_sheet,
        "05_待澄清OpenPoints": op_tables["Open_Points_澄清清单"],
    }


def get_template_tables(template_id: str, items: list[dict[str, Any]]) -> dict[str, list[list[str]]]:
    if template_id == "sys2_internal":
        return _build_sys2_tables(items)
    if template_id == "oem_compliance_matrix":
        return _build_compliance_tables(items)
    if template_id == "open_points_sheet":
        return _build_open_points_tables(items)
    if template_id == "multi_sheet_by_team":
        return _build_multi_sheet_by_team(items)
    return _build_sys2_tables(items)


# =============================================================================
# 2. 原生多格式二进制序列化器（XLSX / DOCX / CSV / MD / REQIF / JSON）
# =============================================================================
def _col_name(idx: int) -> str:
    res = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def serialize_xlsx(sheets: dict[str, list[list[str]]]) -> bytes:
    """生成标准多 Sheet .xlsx 工作簿（Excel / WPS / Numbers 直接打开，含表头加粗样式）"""
    sheet_items = list(sheets.items())

    overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    wb_sheets = []
    wb_rels = [
        '<Relationship Id="rIdStyle" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]
    for i, (name, _) in enumerate(sheet_items, 1):
        safe_name = name[:31].replace("/", "_").replace("\\", "_").replace(":", "_")
        overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets.append(f'<sheet name="{sax.escape(safe_name)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(overrides)
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(wb_rels)
        + "</Relationships>"
    )
    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="2">
    <font><sz val="11"/><name val="Arial"/></font>
    <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
  </fonts>
  <fills count="3">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFD1D5DB"/></left>
      <right style="thin"><color rgb="FFD1D5DB"/></right>
      <top style="thin"><color rgb="FFD1D5DB"/></top>
      <bottom style="thin"><color rgb="FFD1D5DB"/></bottom>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="2">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf>
  </cellXfs>
</styleSheet>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)

        for i, (_, rows) in enumerate(sheet_items, 1):
            col_count = max((len(r) for r in rows), default=1)
            cols_xml = (
                "<cols>"
                + "".join(
                    f'<col min="{c}" max="{c}" width="{28 if c > 2 else 18}" customWidth="1"/>'
                    for c in range(1, col_count + 1)
                )
                + "</cols>"
            )
            rxml = []
            for r_i, row in enumerate(rows, 1):
                style_idx = "1" if r_i == 1 else "0"
                cxml = []
                for c_i, val in enumerate(row):
                    ref = f"{_col_name(c_i)}{r_i}"
                    cxml.append(
                        f'<c r="{ref}" t="inlineStr" s="{style_idx}"><is><t>{sax.escape(str(val))}</t></is></c>'
                    )
                rxml.append(f'<row r="{r_i}">{"".join(cxml)}</row>')
            sheet_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f"{cols_xml}<sheetData>{''.join(rxml)}</sheetData></worksheet>"
            )
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml)
    return buf.getvalue()


def serialize_docx(title: str, sheets: dict[str, list[list[str]]]) -> bytes:
    """生成带边框与加粗表头的标准 Word .docx 需求文档"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

    def wp(t: str, bold: bool = False, size: int = 20) -> str:
        b_tag = "<w:b/>" if bold else ""
        return (
            f'<w:p><w:r><w:rPr>{b_tag}<w:sz w:val="{size}"/></w:rPr>'
            f'<w:t xml:space="preserve">{sax.escape(str(t))}</w:t></w:r></w:p>'
        )

    body_parts = [wp(title, bold=True, size=32)]
    tbl_borders = (
        '<w:tblPr><w:tblBorders>'
        '<w:top w:val="single" w:sz="4" w:color="CBD5E1"/>'
        '<w:left w:val="single" w:sz="4" w:color="CBD5E1"/>'
        '<w:bottom w:val="single" w:sz="4" w:color="CBD5E1"/>'
        '<w:right w:val="single" w:sz="4" w:color="CBD5E1"/>'
        '<w:insideH w:val="single" w:sz="4" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:color="CBD5E1"/>'
        "</w:tblBorders></w:tblPr>"
    )

    for sname, rows in sheets.items():
        body_parts.append(wp(f"■ {sname}", bold=True, size=24))
        tr_xml = []
        for r_idx, row in enumerate(rows):
            is_hdr = r_idx == 0
            shd = '<w:tcPr><w:shd w:val="clear" w:fill="E2E8F0"/></w:tcPr>' if is_hdr else ""
            tcs = "".join(f"<w:tc>{shd}{wp(cell, bold=is_hdr, size=18)}</w:tc>" for cell in row)
            tr_xml.append(f"<w:tr>{tcs}</w:tr>")
        body_parts.append(f"<w:tbl>{tbl_borders}{''.join(tr_xml)}</w:tbl>")
        body_parts.append(wp(""))

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_parts)}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def serialize_csv(sheets: dict[str, list[list[str]]]) -> bytes:
    first_rows = next(iter(sheets.values()), [])
    buf = io.StringIO()
    csv.writer(buf).writerows(first_rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def serialize_markdown(title: str, sheets: dict[str, list[list[str]]]) -> bytes:
    lines = [f"# {title}", ""]
    for sname, rows in sheets.items():
        lines.extend([f"## {sname}", ""])
        if not rows:
            continue
        hdr = rows[0]
        lines.append("| " + " | ".join(hdr) + " |")
        lines.append("| " + " | ".join(["---"] * len(hdr)) + " |")
        for r in rows[1:]:
            safe = [str(c).replace("|", "／").replace("\n", " ") for c in r]
            lines.append("| " + " | ".join(safe) + " |")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def serialize_reqif(items: list[dict[str, Any]]) -> bytes:
    """导出 OMG ReqIF 1.2 标准 XML，便于导入 DOORS / Polarion"""
    objs = []
    for item in items:
        for r in item.get("internal_requirements", []):
            rid = sax.escape(r["internal_req_id"])
            m_txt = "；".join(
                f"[{m['severity']}] {m['missing_field']}" for m in r.get("missing_items", [])
            ) or "无缺失"
            full_desc = (
                f"[{r['module']} | {r.get('readiness_status','READY')}] "
                f"{r['standard_requirement']} | 约束: {r['quantified_constraints']} | "
                f"硬件依赖: {r['hardware_dependencies']} | 缺失项: {m_txt} | "
                f"来源: {item['input_id']} / {r['ontology_source']}"
            )
            objs.append(
                f'        <SPEC-OBJECT IDENTIFIER="OBJ-{rid}">\n'
                f"          <VALUES>\n"
                f'            <ATTRIBUTE-VALUE-STRING THE-VALUE="{rid}"/>\n'
                f'            <ATTRIBUTE-VALUE-STRING THE-VALUE="{sax.escape(full_desc)}"/>\n'
                f"          </VALUES>\n"
                f"        </SPEC-OBJECT>"
            )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<REQ-IF xmlns="http://www.omg.org/spec/ReqIF/20110401/reqif.xsd">\n'
        "  <CORE-CONTENT>\n"
        "    <REQ-IF-CONTENT>\n"
        "      <SPEC-OBJECTS>\n"
        + "\n".join(objs)
        + "\n      </SPEC-OBJECTS>\n"
        "    </REQ-IF-CONTENT>\n"
        "  </CORE-CONTENT>\n"
        "</REQ-IF>\n"
    )
    return xml.encode("utf-8")


def export_document(
    items: list[dict[str, Any]],
    template_id: str,
    fmt: str,
) -> tuple[bytes, str, str]:
    """统一导出入口，返回 (file_bytes, filename, content_type)"""
    tpl_meta = next((t for t in TEMPLATE_CATALOG if t["id"] == template_id), TEMPLATE_CATALOG[0])
    title = tpl_meta["name"]
    fmt = fmt.lower().lstrip(".")

    if template_id == "doors_reqif" or fmt == "reqif":
        return (
            serialize_reqif(items),
            "internal_requirements_DOORS.reqif",
            "application/xml; charset=utf-8",
        )

    sheets = get_template_tables(template_id, items)

    if fmt == "xlsx":
        return (
            serialize_xlsx(sheets),
            f"export_{template_id}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    if fmt == "docx":
        return (
            serialize_docx(title, sheets),
            f"export_{template_id}.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    if fmt == "csv":
        return (
            serialize_csv(sheets),
            f"export_{template_id}.csv",
            "text/csv; charset=utf-8",
        )
    if fmt == "md":
        return (
            serialize_markdown(title, sheets),
            f"export_{template_id}.md",
            "text/markdown; charset=utf-8",
        )
    if fmt == "json":
        payload = {"template": tpl_meta, "items": items, "tables": sheets}
        return (
            json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
            f"export_{template_id}.json",
            "application/json; charset=utf-8",
        )
    raise ValueError(f"不支持的导出格式: {fmt}")


def build_preset_template_files(out_dir: Path, sample_items: list[dict[str, Any]]) -> list[Path]:
    """预先在 templates/ 目录生成 5 套可直接双击打开的预制结构样例文档"""
    out_dir.mkdir(parents=True, exist_ok=True)
    presets = [
        ("sys2_internal", "xlsx", "01_内部研发评审单_ASPICE_SYS2模板.xlsx"),
        ("oem_compliance_matrix", "xlsx", "02_车企合规响应矩阵_ComplianceMatrix模板.xlsx"),
        ("open_points_sheet", "docx", "03_车企待澄清清单_OpenPoints模板.docx"),
        ("multi_sheet_by_team", "xlsx", "04_跨部门分工多Sheet工作簿模板.xlsx"),
        ("doors_reqif", "reqif", "05_DOORS标准交换文件_ReqIF模板.reqif"),
    ]
    created: list[Path] = []
    for tpl_id, fmt, fname in presets:
        data, _, _ = export_document(sample_items, tpl_id, fmt)
        p = out_dir / fname
        p.write_bytes(data)
        created.append(p)
    return created
