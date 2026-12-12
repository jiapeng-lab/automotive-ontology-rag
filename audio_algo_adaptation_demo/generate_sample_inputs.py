#!/usr/bin/env python3
"""
纯标准库生成 4 种真实汽车行业格式的车企需求样例文件（放入 sample_multi_format_inputs/）：
1. OEM_D_Audio_SOR.xlsx     — 真实多 Sheet + 含合并单元格的 Excel 工作簿（Excel 可直接打开）
2. OEM_E_Cockpit_RFQ.docx   — 真实含正文 + 嵌入需求表格的 Word 文档（Word 可直接打开）
3. OEM_F_DOORS_Export.reqif — 真实 DOORS/Polarion 标准的 ReqIF XML 需求交换文件
4. OEM_G_Email_Memo.md      — 模拟客户邮件/会议纪要文本
"""

from __future__ import annotations

import xml.sax.saxutils as sax
import zipfile
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "sample_multi_format_inputs"


def create_sample_xlsx(path: Path) -> None:
    """用纯标准库 zipfile 构造完全合规、Excel 可直接打开的多 Sheet + 合并单元格 .xlsx"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

    workbook = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Audio_Algo" sheetId="1" r:id="rId1"/>
    <sheet name="Safety_AVAS" sheetId="2" r:id="rId2"/>
  </sheets>
</workbook>"""

    wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
</Relationships>"""

    def make_sheet(rows: list[list[str]], merges: list[str] | None = None) -> str:
        col_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        row_xml = []
        for r_idx, row in enumerate(rows, 1):
            cells = []
            for c_idx, val in enumerate(row):
                if val == "":
                    continue
                ref = f"{col_letters[c_idx]}{r_idx}"
                esc = sax.escape(val)
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{esc}</t></is></c>')
            row_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
        merge_xml = ""
        if merges:
            m_tags = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
            merge_xml = f'<mergeCells count="{len(merges)}">{m_tags}</mergeCells>'
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData>{merge_xml}</worksheet>'
        )

    # Sheet1 刻意使用 A2:A3 合并单元格，验证解析器自动向下填充父级模块！
    sheet1_rows = [
        ["一级模块", "Req_ID", "优先级", "需求描述", "备注"],
        ["座舱沉浸声学", "XLSX-AUD-01", "M", "希望全车营造3D天空全景沉浸环绕声场，但受造型限制暂不打算在顶棚开孔装天空喇叭。", "重点评估降级效果"],
        ["", "XLSX-AUD-02", "M", "前排主副驾需要双区独立私密听音功能，主驾导航播报和副驾看视频互不打扰。", "需核对头枕通道"],
    ]
    sheet2_rows = [
        ["模块", "Req_ID", "级别", "技术要求"],
        ["主动安全声学", "XLSX-SAFE-01", "M", "纯电车型需配置随油门线性变化的运动模拟声浪，同时满足低速行人警示音AVAS法规。"],
    ]

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", make_sheet(sheet1_rows, merges=["A2:A3"]))
        zf.writestr("xl/worksheets/sheet2.xml", make_sheet(sheet2_rows))


def create_sample_docx(path: Path) -> None:
    """用纯标准库 zipfile 构造合规、Word 可直接打开的 .docx（含正文段落 + 需求表格）"""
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

    def w_p(text: str) -> str:
        return f"<w:p><w:r><w:t>{sax.escape(text)}</w:t></w:r></w:p>"

    def w_row(cells: list[str]) -> str:
        tds = "".join(f"<w:tc>{w_p(c)}</w:tc>" for c in cells)
        return f"<w:tr>{tds}</w:tr>"

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + w_p("OEM-E 智能座舱声学系统技术需求书 (RFQ v1.1)")
        + w_p("1. 高速粗糙路面工况下要求实现全车 RNC 主动路噪消除 >=6dB，目前平台仅有 12 路功放和 2 颗前桥加速度计。")
        + "<w:tbl>"
        + w_row(["需求编号", "优先级", "需求内容"])
        + w_row(["DOCX-REQ-01", "O", "针对车载蓝牙和在线流媒体压缩音源，要求实现实时音质修复与高频细节还原。"])
        + "</w:tbl>"
        + "</w:body></w:document>"
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)


def create_sample_reqif(path: Path) -> None:
    """构造汽车行业 DOORS / Polarion 标准的 ReqIF XML 需求样例"""
    reqif_xml = """<?xml version="1.0" encoding="UTF-8"?>
<REQ-IF xmlns="http://www.omg.org/spec/ReqIF/20110401/reqif.xsd">
  <CORE-CONTENT>
    <REQ-IF-CONTENT>
      <SPEC-OBJECTS>
        <SPEC-OBJECT IDENTIFIER="DOORS-OBJ-101">
          <VALUES>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="REQIF-AUD-101"/>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="要求具备主动路噪抵消(RNC)功能压制30-300Hz路面轰鸣，同时支持主驾头枕独立导航播报。"/>
          </VALUES>
        </SPEC-OBJECT>
      </SPEC-OBJECTS>
    </REQ-IF-CONTENT>
  </CORE-CONTENT>
</REQ-IF>
"""
    path.write_text(reqif_xml, encoding="utf-8")


def create_sample_md(path: Path) -> None:
    md_text = """# 车企 G 立项沟通邮件纪要

> 以下为客户音频负责人邮件中提出的初步需求：

- 希望新款纯电轿跑具备随油门踏板线性变化的运动模拟声浪，并满足车外低速行人警示音 AVAS 法规。
- 同时希望优化蓝牙流媒体压缩音源的高频细节还原，提升中高频听感清晰度。
"""
    path.write_text(md_text, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    create_sample_xlsx(OUT_DIR / "OEM_D_Audio_SOR.xlsx")
    create_sample_docx(OUT_DIR / "OEM_E_Cockpit_RFQ.docx")
    create_sample_reqif(OUT_DIR / "OEM_F_DOORS_Export.reqif")
    create_sample_md(OUT_DIR / "OEM_G_Email_Memo.md")
    print(f"已生成 4 种多格式车企需求样例至: {OUT_DIR}")


if __name__ == "__main__":
    main()
