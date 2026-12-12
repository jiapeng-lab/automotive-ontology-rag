#!/usr/bin/env python3
"""
零外部依赖的多格式车企需求文档统一解析器（纯 Python 3 标准库）。

原生支持汽车行业常见的 7 类需求输入源（单个文件或整个文件夹批量导入）：
1. .xlsx  — Excel 工作簿（原生解析多 Sheet + 自动展开合并单元格 + 智能表头归一化）
2. .csv   — CSV 表格（自动识别 UTF-8 / UTF-8-BOM / GBK 编码 + 智能表头归一化）
3. .docx  — Word 文档（原生提取正文需求条目 + 嵌入需求表格）
4. .reqif / .xml — 汽车行业 DOORS / Polarion 标准 ReqIF 需求交换文件
5. .md / .txt — 邮件纪要、Markdown 清单或纯文本逐行需求
6. .json  — 结构化需求数组
7. .pdf   — 自动探测 pypdf / pdfplumber / pdftotext / macOS PDFKit 兜底提取

统一输出标准中间列表：
  [{"input_id": ..., "oem": ..., "priority": ..., "text": ..., "source_ref": ...}, ...]
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

SUPPORTED_EXTS = {".xlsx", ".csv", ".docx", ".reqif", ".xml", ".md", ".txt", ".json", ".pdf"}

# 常见车企表格表头同义词映射（自动适配不同车企千奇百怪的列名）
ID_HEADERS = {"req_id", "id", "requirement_id", "reqid", "编号", "需求编号", "需求id", "条目编号", "序号"}
TEXT_HEADERS = {
    "text", "raw_text", "requirement", "description", "spec", "specification",
    "customer_req", "customer_requirement", "original_requirement_text",
    "车企原始需求描述", "需求描述", "需求内容", "原始需求", "技术要求", "规格描述", "需求",
}
EXTRA_TEXT_HEADERS = {"车企期望目标", "目标", "备注", "说明", "target", "note", "remarks", "condition", "工况"}
OEM_HEADERS = {"oem", "customer", "project", "车企", "客户", "车企项目", "车型", "项目"}
PRIO_HEADERS = {"priority", "level", "priority_level", "mandatory", "优先级", "需求优先级", "强制级别", "级别"}
GROUP_HEADERS = {"module", "domain", "category", "section", "一级模块", "二级模块", "模块", "分类", "子系统", "功能域"}


def _norm_header(h: str) -> str:
    return re.sub(r"[\s\-]+", "_", h.strip().lower())


def _find_col(headers: list[str], candidates: set[str]) -> int | None:
    normed = [_norm_header(h) for h in headers]
    for idx, nh in enumerate(normed):
        if nh in candidates:
            return idx
    for idx, nh in enumerate(normed):
        if any(c in nh for c in candidates if len(c) >= 2):
            return idx
    return None


def _table_rows_to_records(
    rows: list[list[str]],
    source_name: str,
    default_oem: str,
) -> list[dict[str, str]]:
    """将任意二维表格（来自 XLSX / CSV / DOCX 表格）智能转换为标准需求列表"""
    # 跳过顶部空白行，找到表头行
    header_idx = None
    for i, r in enumerate(rows[:10]):
        non_empty = [c.strip() for c in r if c and c.strip()]
        if len(non_empty) >= 2:
            if _find_col(r, TEXT_HEADERS) is not None or _find_col(r, ID_HEADERS) is not None:
                header_idx = i
                break
    if header_idx is None:
        # 找不到典型表头时，回退到第一行非空行
        for i, r in enumerate(rows):
            if any(c.strip() for c in r):
                header_idx = i
                break
    if header_idx is None:
        return []

    headers = [c.strip() for c in rows[header_idx]]
    id_col = _find_col(headers, ID_HEADERS)
    text_col = _find_col(headers, TEXT_HEADERS)
    oem_col = _find_col(headers, OEM_HEADERS)
    prio_col = _find_col(headers, PRIO_HEADERS)
    group_cols = [i for i, h in enumerate(headers) if _norm_header(h) in GROUP_HEADERS]
    extra_cols = [i for i, h in enumerate(headers) if _norm_header(h) in EXTRA_TEXT_HEADERS]

    # 如果没识别出专门的需求描述列，选平均文本最长的列
    if text_col is None:
        best_col, best_len = 0, -1.0
        body = rows[header_idx + 1 :]
        for c in range(len(headers)):
            avg_l = sum(len(r[c]) for r in body if c < len(r)) / max(1, len(body))
            if avg_l > best_len:
                best_len, best_col = avg_l, c
        text_col = best_col

    records: list[dict[str, str]] = []
    seq = 1
    for r_idx, row in enumerate(rows[header_idx + 1 :], start=header_idx + 2):
        def get_cell(col: int | None) -> str:
            if col is None or col >= len(row):
                return ""
            return row[col].strip()

        main_text = get_cell(text_col)
        if not main_text or len(main_text) < 3:
            continue

        # 拼接父级模块路径与目标/备注列，保证上下文不丢失
        prefix_parts = [get_cell(gc) for gc in group_cols if get_cell(gc)]
        suffix_parts = [
            f"{headers[ec]}: {get_cell(ec)}"
            for ec in extra_cols
            if ec != text_col and get_cell(ec) and get_cell(ec) not in main_text
        ]
        full_text = main_text
        if prefix_parts:
            full_text = f"[{' / '.join(prefix_parts)}] " + full_text
        if suffix_parts:
            full_text += "（" + "；".join(suffix_parts) + "）"

        req_id = get_cell(id_col) or f"{Path(source_name).stem[:12]}-{seq:03d}"
        oem = get_cell(oem_col) or default_oem
        prio = get_cell(prio_col) or "M"
        records.append(
            {
                "input_id": req_id,
                "oem": oem,
                "priority": prio,
                "text": full_text,
                "source_ref": f"{source_name} / Row {r_idx}",
            }
        )
        seq += 1
    return records


# =============================================================================
# 1. 原生 .xlsx 解析（支持多 Sheet + 合并单元格自动向下/向右展开）
# =============================================================================
def _col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def _parse_cell_ref(ref: str) -> tuple[int, int]:
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    if not m:
        return 0, 0
    return int(m.group(2)) - 1, _col_letters_to_idx(m.group(1))


def load_xlsx(path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    with zipfile.ZipFile(path, "r") as zf:
        # 读取共享字符串表 sharedStrings.xml
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"]
                    shared_strings.append("".join(parts))

        # 读取工作表名称与路径映射
        sheet_entries: list[tuple[str, str]] = []
        if "xl/workbook.xml" in zf.namelist() and "xl/_rels/workbook.xml.rels" in zf.namelist():
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rid_to_target: dict[str, str] = {}
            for rel in rels_root:
                rid = rel.attrib.get("Id")
                tgt = rel.attrib.get("Target", "")
                if rid and tgt:
                    rid_to_target[rid] = tgt.lstrip("/")
            for sh in wb_root.iter():
                if sh.tag.endswith("}sheet") or sh.tag == "sheet":
                    name = sh.attrib.get("name", "Sheet")
                    rid = next((v for k, v in sh.attrib.items() if k.endswith("}id") or k == "r:id"), "")
                    tgt = rid_to_target.get(rid, "")
                    if tgt:
                        full_tgt = tgt if tgt.startswith("xl/") else f"xl/{tgt}"
                        if full_tgt in zf.namelist():
                            sheet_entries.append((name, full_tgt))
        if not sheet_entries:
            for name in sorted(zf.namelist()):
                if re.match(r"xl/worksheets/sheet\d+\.xml$", name):
                    sheet_entries.append((Path(name).stem, name))

        for sheet_name, xml_path in sheet_entries:
            root = ET.fromstring(zf.read(xml_path))
            grid: dict[tuple[int, int], str] = {}
            max_r, max_c = 0, 0

            for cell in root.iter():
                if not (cell.tag.endswith("}c") or cell.tag == "c"):
                    continue
                ref = cell.attrib.get("r", "")
                if not ref:
                    continue
                r, c = _parse_cell_ref(ref)
                ctype = cell.attrib.get("t", "")
                val = ""
                if ctype == "s":
                    v_el = next((ch for ch in cell if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text and v_el.text.isdigit():
                        idx = int(v_el.text)
                        if idx < len(shared_strings):
                            val = shared_strings[idx]
                elif ctype == "inlineStr":
                    val = "".join(t.text or "" for t in cell.iter() if t.tag.endswith("}t") or t.tag == "t")
                else:
                    v_el = next((ch for ch in cell if ch.tag.endswith("}v") or ch.tag == "v"), None)
                    if v_el is not None and v_el.text:
                        val = v_el.text
                grid[(r, c)] = val.strip()
                max_r, max_c = max(max_r, r), max(max_c, c)

            # 自动展开合并单元格（核心工程能力：保留父级模块分组信息）
            for mc in root.iter():
                if mc.tag.endswith("}mergeCell") or mc.tag == "mergeCell":
                    mref = mc.attrib.get("ref", "")
                    if ":" in mref:
                        s_ref, e_ref = mref.split(":", 1)
                        sr, sc = _parse_cell_ref(s_ref)
                        er, ec = _parse_cell_ref(e_ref)
                        top_val = grid.get((sr, sc), "")
                        if top_val:
                            for rr in range(sr, er + 1):
                                for cc in range(sc, ec + 1):
                                    grid.setdefault((rr, cc), top_val)
                                    if not grid[(rr, cc)]:
                                        grid[(rr, cc)] = top_val

            if not grid:
                continue
            rows = [[grid.get((r, c), "") for c in range(max_c + 1)] for r in range(max_r + 1)]
            records.extend(
                _table_rows_to_records(rows, f"{path.name} [Sheet:{sheet_name}]", path.stem)
            )
    return records


# =============================================================================
# 2. CSV 解析（自动兼容 UTF-8-BOM / UTF-8 / GBK）
# =============================================================================
def load_csv_file(path: Path) -> list[dict[str, str]]:
    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = path.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    rows = list(csv.reader(text.splitlines()))
    return _table_rows_to_records(rows, path.name, path.stem)


# =============================================================================
# 3. 原生 .docx 解析（同时提取 Word 表格与需求段落）
# =============================================================================
def load_docx(path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    with zipfile.ZipFile(path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return []
        root = ET.fromstring(zf.read("word/document.xml"))
        body = next((el for el in root.iter() if el.tag.endswith("}body") or el.tag == "body"), root)

        table_idx = 0
        para_seq = 1
        for child in body:
            tag = child.tag.split("}")[-1]
            if tag == "tbl":
                table_idx += 1
                rows: list[list[str]] = []
                for tr in child:
                    if tr.tag.split("}")[-1] != "tr":
                        continue
                    row_vals = []
                    for tc in tr:
                        if tc.tag.split("}")[-1] != "tc":
                            continue
                        cell_txt = "".join(
                            t.text or "" for t in tc.iter() if t.tag.split("}")[-1] == "t"
                        ).strip()
                        row_vals.append(cell_txt)
                    if any(row_vals):
                        rows.append(row_vals)
                records.extend(
                    _table_rows_to_records(rows, f"{path.name} [Table#{table_idx}]", path.stem)
                )
            elif tag == "p":
                p_txt = "".join(
                    t.text or "" for t in child.iter() if t.tag.split("}")[-1] == "t"
                ).strip()
                # 只提取包含实质诉求的段落（自动过滤封面标题与纯章节名）
                if len(p_txt) >= 14 and any(
                    k in p_txt for k in ("需要", "要求", "必须", "支持", "实现", "希望", "具备", "满足", "MUST", "SHALL", "SHOULD")
                ):
                    records.append(
                        {
                            "input_id": f"{path.stem[:10]}-P{para_seq:02d}",
                            "oem": path.stem,
                            "priority": "M",
                            "text": p_txt,
                            "source_ref": f"{path.name} [Paragraph #{para_seq}]",
                        }
                    )
                    para_seq += 1
    return records


# =============================================================================
# 4. 汽车行业标准 ReqIF / XML 解析（DOORS / Polarion 导出件）
# =============================================================================
def load_reqif(path: Path) -> list[dict[str, str]]:
    root = ET.fromstring(path.read_text(encoding="utf-8", errors="ignore"))
    records: list[dict[str, str]] = []
    seq = 1
    for obj in root.iter():
        if obj.tag.split("}")[-1] != "SPEC-OBJECT":
            continue
        oid = obj.attrib.get("IDENTIFIER", f"REQIF-{seq:03d}")
        vals: list[str] = []
        for el in obj.iter():
            tname = el.tag.split("}")[-1]
            if tname in ("ATTRIBUTE-VALUE-STRING", "ATTRIBUTE-VALUE-XHTML"):
                the_val = el.attrib.get("THE-VALUE", "").strip()
                if the_val:
                    vals.append(the_val)
                else:
                    inner = " ".join(x.strip() for x in el.itertext() if x.strip())
                    if inner:
                        vals.append(inner)
        if vals:
            # 取最长字段作为主需求描述，其余短字段作编号/补充
            vals_sorted = sorted(vals, key=len, reverse=True)
            main_text = vals_sorted[0]
            short_id = next((v for v in vals if len(v) <= 24 and re.search(r"[A-Za-z0-9\-_]+", v) and v != main_text), oid)
            records.append(
                {
                    "input_id": short_id,
                    "oem": path.stem,
                    "priority": "M",
                    "text": main_text,
                    "source_ref": f"{path.name} [SPEC-OBJECT:{oid}]",
                }
            )
            seq += 1
    return records


# =============================================================================
# 5. Markdown / TXT / JSON / PDF 解析
# =============================================================================
def load_text_or_md(path: Path) -> list[dict[str, str]]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    records: list[dict[str, str]] = []
    seq = 1
    for lineno, line in enumerate(raw.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(">") or s.startswith("---"):
            continue
        # 去掉列表符号
        s_clean = re.sub(r"^(\-|\*|\d+[\.、\)])\s*", "", s).strip()
        if len(s_clean) >= 8:
            records.append(
                {
                    "input_id": f"{path.stem[:10]}-L{seq:02d}",
                    "oem": path.stem,
                    "priority": "M",
                    "text": s_clean,
                    "source_ref": f"{path.name} / Line {lineno}",
                }
            )
            seq += 1
    return records


def load_json_file(path: Path) -> list[dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("requirements") or data.get("items") or [data]
    records: list[dict[str, str]] = []
    for i, item in enumerate(data, 1):
        if not isinstance(item, dict):
            continue
        txt = item.get("text") or item.get("raw_text") or item.get("requirement") or item.get("description") or ""
        if not txt:
            continue
        records.append(
            {
                "input_id": str(item.get("input_id") or item.get("req_id") or f"{path.stem[:10]}-{i:03d}"),
                "oem": str(item.get("oem") or item.get("project") or path.stem),
                "priority": str(item.get("priority") or "M"),
                "text": str(txt),
                "source_ref": f"{path.name} [item #{i}]",
            }
        )
    return records


def load_pdf(path: Path) -> list[dict[str, str]]:
    """PDF 提取：自动优先尝试 pypdf -> pdftotext -> macOS swift PDFKit"""
    extracted = ""
    try:
        import pypdf  # type: ignore
        reader = pypdf.PdfReader(str(path))
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        if shutil.which("pdftotext"):
            extracted = subprocess.check_output(["pdftotext", str(path), "-"], text=True, errors="ignore")
        elif sys.platform == "darwin" and shutil.which("swift"):
            swift_code = (
                "import Foundation; import PDFKit; "
                f'let u = URL(fileURLWithPath: "{path}"); '
                "if let d = PDFDocument(url: u) { "
                "for i in 0..<d.pageCount { print(d.page(at: i)?.string ?? \"\") } }"
            )
            extracted = subprocess.check_output(["swift", "-e", swift_code], text=True, errors="ignore")
        else:
            raise RuntimeError("当前环境未安装 pypdf 或 pdftotext，请先安装 pypdf 或转为 .docx/.xlsx/.txt")

    records: list[dict[str, str]] = []
    seq = 1
    for line in extracted.splitlines():
        s = line.strip()
        if len(s) >= 12 and any(k in s for k in ("需要", "要求", "必须", "支持", "实现", "MUST", "SHALL", "SHOULD")):
            records.append(
                {
                    "input_id": f"{path.stem[:10]}-PDF{seq:02d}",
                    "oem": path.stem,
                    "priority": "M",
                    "text": s,
                    "source_ref": f"{path.name} [PDF]",
                }
            )
            seq += 1
    return records


def load_requirements_from_path(target: str | Path) -> list[dict[str, str]]:
    """统一入口：支持单个文件或整个目录批量解析"""
    p = Path(target)
    if not p.exists():
        raise FileNotFoundError(f"找不到输入路径: {p}")

    files = sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in SUPPORTED_EXTS) if p.is_dir() else [p]
    all_records: list[dict[str, str]] = []

    for f in files:
        ext = f.suffix.lower()
        if ext == ".xlsx":
            all_records.extend(load_xlsx(f))
        elif ext == ".csv":
            all_records.extend(load_csv_file(f))
        elif ext == ".docx":
            all_records.extend(load_docx(f))
        elif ext in (".reqif", ".xml"):
            all_records.extend(load_reqif(f))
        elif ext in (".md", ".txt"):
            all_records.extend(load_text_or_md(f))
        elif ext == ".json":
            all_records.extend(load_json_file(f))
        elif ext == ".pdf":
            all_records.extend(load_pdf(f))
    return all_records


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python3 input_loader.py <文件或目录路径>")
        raise SystemExit(1)
    recs = load_requirements_from_path(sys.argv[1])
    print(f"成功从 {sys.argv[1]} 解析出 {len(recs)} 条车企需求：")
    for r in recs:
        print(f"  - [{r['input_id']}] ({r['source_ref']}): {r['text'][:85]}")
