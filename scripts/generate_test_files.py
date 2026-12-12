#!/usr/bin/env python3
"""
一键在仓库根目录 test_files/ 生成覆盖全部 8 种格式的真实风格测试文件，方便直接拖拽进网页工作台测试：
1. 01_德系车企A_多Sheet合并单元格需求表.xlsx
2. 02_新势力车企B_座舱声学RFQ.docx
3. 03_合资车企C_合规功能清单.csv
4. 04_DOORS系统导出_标准ReqIF需求.reqif
5. 05_客户音频负责人_邮件纪要.md
6. 06_项目评审会_纯文本纪要.txt
7. 07_车企PLM系统导出_结构化需求.json
8. 08_车企技术规范书_SOR原文.pdf
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import xml.sax.saxutils as sax
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TEST_DIR = ROOT_DIR / "test_files"


def make_xlsx(path: Path) -> None:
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
    <sheet name="Acoustic_Algo" sheetId="1" r:id="rId1"/>
    <sheet name="EV_Sound_Safety" sheetId="2" r:id="rId2"/>
  </sheets>
</workbook>"""
    wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
</Relationships>"""

    def build_sheet(rows: list[list[str]], merges: list[str] | None = None) -> str:
        cols = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        rxml = []
        for r_i, row in enumerate(rows, 1):
            cxml = []
            for c_i, val in enumerate(row):
                if val == "":
                    continue
                cxml.append(
                    f'<c r="{cols[c_i]}{r_i}" t="inlineStr"><is><t>{sax.escape(val)}</t></is></c>'
                )
            rxml.append(f'<row r="{r_i}">{"".join(cxml)}</row>')
        mxml = (
            f'<mergeCells count="{len(merges)}">'
            + "".join(f'<mergeCell ref="{m}"/>' for m in merges)
            + "</mergeCells>"
            if merges
            else ""
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(rxml)}</sheetData>{mxml}</worksheet>'
        )

    s1 = [
        ["一级模块", "Req_ID", "优先级", "需求描述", "备注"],
        ["座舱沉浸声学", "XLSX-01", "M", "旗舰纯电SUV希望搭载3D天空全景沉浸环绕声场，但受全景天幕造型限制暂不打算在顶棚开孔装天空喇叭。", "请评估虚拟高度降级方案"],
        ["", "XLSX-02", "M", "要求高速粗糙路面下实现全车主动路噪消除(RNC)，30-300Hz胎噪降噪量>=5dB，目前平台仅提供12路功放和2颗前桥加速度计。", "需标出硬件缺口"],
        ["", "XLSX-03", "M", "需要前排主副驾双区独立私密声区，主驾听导航和电话时副驾看视频互不打扰。", "核对副驾头枕要求"],
    ]
    s2 = [
        ["模块", "Req_ID", "级别", "技术要求"],
        ["声浪与法规", "XLSX-04", "M", "纯电车型需配置随油门踏板线性变化的运动模拟声浪，同时满足低速行人警示音AVAS法规。"],
        ["音质增强", "XLSX-05", "O", "针对蓝牙和在线流媒体压缩音源，要求具备实时音质修复与高频细节还原能力。"],
    ]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", build_sheet(s1, merges=["A2:A4"]))
        zf.writestr("xl/worksheets/sheet2.xml", build_sheet(s2))


def make_docx(path: Path) -> None:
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

    def wp(t: str) -> str:
        return f"<w:p><w:r><w:t>{sax.escape(t)}</w:t></w:r></w:p>"

    def wtr(cells: list[str]) -> str:
        return "<w:tr>" + "".join(f"<w:tc>{wp(c)}</w:tc>" for c in cells) + "</w:tr>"

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + wp("新势力车企B 智能座舱音响算法招标需求书 (RFQ v2.0)")
        + wp("1. 高速粗糙路面工况下要求实现全车 RNC 主动路噪消除 >=6dB，同时支持主驾头枕私密导航播报。")
        + wp("2. 需支持三维沉浸环绕声场，营造音乐厅立体听感，兼容立体声音源上混。")
        + "<w:tbl>"
        + wtr(["需求编号", "优先级", "需求内容"])
        + wtr(["DOCX-01", "M", "要求具备车内运动加速模拟声浪，并满足低速行人警示音 AVAS 安全合规。"])
        + wtr(["DOCX-02", "O", "要求对车载蓝牙及流媒体压缩音源进行实时音质修复，恢复高频细节。"])
        + "</w:tbl>"
        + "</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)


def make_csv(path: Path) -> None:
    rows = [
        ["Req_ID", "车企项目", "需求优先级", "车企原始需求描述", "车企期望目标"],
        ["CSV-01", "合资车企C-B级电轿", "M", "需要全车主动路噪消除(RNC)压制30-300Hz粗糙路面胎噪轰鸣。", "目标降噪>=5dB"],
        ["CSV-02", "合资车企C-B级电轿", "M", "要求主副驾双区独立听音，主驾导航通话不干扰副驾娱乐。", "双区头枕声区"],
        ["CSV-03", "合资车企C-B级电轿", "O", "针对蓝牙流媒体压缩音源实现高频细节还原与实时音质修复。", "提升无损听感"],
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def make_reqif(path: Path) -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<REQ-IF xmlns="http://www.omg.org/spec/ReqIF/20110401/reqif.xsd">
  <CORE-CONTENT>
    <REQ-IF-CONTENT>
      <SPEC-OBJECTS>
        <SPEC-OBJECT IDENTIFIER="DOORS-OBJ-201">
          <VALUES>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="REQIF-201"/>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="要求具备主动路噪抵消(RNC)功能压制30-300Hz胎噪轰鸣，且主驾头枕支持独立私密导航播报。"/>
          </VALUES>
        </SPEC-OBJECT>
        <SPEC-OBJECT IDENTIFIER="DOORS-OBJ-202">
          <VALUES>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="REQIF-202"/>
            <ATTRIBUTE-VALUE-STRING THE-VALUE="希望全车支持3D天空全景沉浸环绕声场，若无顶棚天空喇叭请提供降级方案说明。"/>
          </VALUES>
        </SPEC-OBJECT>
      </SPEC-OBJECTS>
    </REQ-IF-CONTENT>
  </CORE-CONTENT>
</REQ-IF>
"""
    path.write_text(xml, encoding="utf-8")


def make_md(path: Path) -> None:
    path.write_text(
        "# 客户音频负责人沟通邮件纪要\n\n"
        "> 整理自 2026 款纯电轿跑项目前期对齐邮件：\n\n"
        "- 希望新款纯电轿跑具备随油门踏板线性变化的运动模拟声浪，并满足低速行人警示音 AVAS 法规要求。\n"
        "- 希望在没有顶棚开孔装天空喇叭的前提下，尽可能营造 3D 沉浸环绕声场体验。\n"
        "- 同时优化蓝牙和在线流媒体压缩音源的高频细节还原。\n",
        encoding="utf-8",
    )


def make_txt(path: Path) -> None:
    path.write_text(
        "项目评审会口头需求记录（2026-12）\n"
        "1. 客户强调高速粗糙路面胎噪必须明显降低，要求 RNC 主动路噪消除，目前平台只有 2 颗前桥加速度计和 12 路功放。\n"
        "2. 客户希望前排主副驾双区独立私密声区，导航和副驾视频互不串扰。\n"
        "3. 电动车低速行人警示音 AVAS 与运动加速模拟声浪作为强制项纳入立项。\n",
        encoding="utf-8",
    )


def make_json(path: Path) -> None:
    data = {
        "project": "OEM-PLM-2027-EV",
        "requirements": [
            {
                "req_id": "PLM-JSON-01",
                "oem": "车企PLM导出",
                "priority": "M",
                "text": "要求实现全车 RNC 主动路噪消除 >=5dB，并同时搭载主副驾双区独立私密声区。",
            },
            {
                "req_id": "PLM-JSON-02",
                "oem": "车企PLM导出",
                "priority": "M",
                "text": "电动车需要配置运动加速模拟声浪以及符合法规的低速行人警示音 AVAS。",
            },
            {
                "req_id": "PLM-JSON-03",
                "oem": "车企PLM导出",
                "priority": "O",
                "text": "要求对蓝牙及流媒体压缩音源做实时音质修复和高频细节还原。",
            },
        ],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def make_pdf(path: Path) -> None:
    """在 macOS 上用原生 Swift + AppKit/PDF 生成支持中文可选中提取的标准 PDF；其他平台生成纯英文标准 PDF"""
    lines = [
        "OEM Technical Statement of Requirements (SOR) - Automotive Audio",
        "1. MUST support active road noise cancellation (RNC) >= 5dB for 30-300Hz tire noise.",
        "2. 要求支持主副驾双区独立私密声区 (Personal Audio Zone)，主驾导航与副驾娱乐互不干扰。",
        "3. 希望实现 3D 天空全景沉浸环绕声场 (SS3D)，并支持蓝牙流媒体压缩音源实时音质修复。",
        "4. 必须支持车内运动加速模拟声浪 (ESE) 与车外低速行人警示音 (AVAS)。",
    ]
    if sys.platform == "darwin" and shutil.which("swift"):
        joined_json = json.dumps("\n\n".join(lines), ensure_ascii=False)
        swift_src = f"""
import Cocoa
let outPath = "{path}"
let text = {joined_json}
var pageRect = CGRect(x: 0, y: 0, width: 595, height: 842)
guard let ctx = CGContext(URL(fileURLWithPath: outPath) as CFURL, mediaBox: &pageRect, nil) else {{ exit(1) }}
ctx.beginPDFPage(nil)
let nsCtx = NSGraphicsContext(cgContext: ctx, flipped: false)
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = nsCtx
let attrs: [NSAttributedString.Key: Any] = [
    .font: NSFont.systemFont(ofSize: 13),
    .foregroundColor: NSColor.black
]
(text as NSString).draw(in: NSRect(x: 48, y: 80, width: 500, height: 700), withAttributes: attrs)
NSGraphicsContext.restoreGraphicsState()
ctx.endPDFPage()
ctx.closePDF()
"""
        subprocess.check_call(["swift", "-e", swift_src])
    else:
        # 跨平台纯标准库最小合法 ASCII PDF 兜底
        en_lines = [
            "OEM Technical SOR - Automotive Audio",
            "1. MUST support RNC active road noise cancellation >= 5dB.",
            "2. MUST support Personal Audio Zone dual-zone headrest audio.",
            "3. SHOULD support SS3D surround sound and AudioRestore for Bluetooth streaming.",
            "4. MUST support ESE engine sound enhancement and AVAS pedestrian warning.",
        ]
        stream_ops = ["BT", "/F1 12 Tf", "50 760 Td", "18 TL"]
        for i, ln in enumerate(en_lines):
            esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_ops.append(f"({esc}) Tj" if i == 0 else f"T* ({esc}) Tj")
        stream_ops.append("ET")
        stream = "\n".join(stream_ops).encode("ascii")
        objs = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
            b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
            f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        ]
        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for o in objs:
            offsets.append(len(out))
            out.extend(o)
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
        path.write_bytes(bytes(out))


def main() -> None:
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    make_xlsx(TEST_DIR / "01_德系车企A_多Sheet合并单元格需求表.xlsx")
    make_docx(TEST_DIR / "02_新势力车企B_座舱声学RFQ.docx")
    make_csv(TEST_DIR / "03_合资车企C_合规功能清单.csv")
    make_reqif(TEST_DIR / "04_DOORS系统导出_标准ReqIF需求.reqif")
    make_md(TEST_DIR / "05_客户音频负责人_邮件纪要.md")
    make_txt(TEST_DIR / "06_项目评审会_纯文本纪要.txt")
    make_json(TEST_DIR / "07_车企PLM系统导出_结构化需求.json")
    make_pdf(TEST_DIR / "08_车企技术规范书_SOR原文.pdf")
    print(f"✅ 已生成全部 8 种格式的测试文件至: {TEST_DIR}")
    for p in sorted(TEST_DIR.iterdir()):
        print(f"  - {p.name} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
