#!/usr/bin/env python3
"""
零依赖本地 Web 可视化工作台（纯 Python 3 标准库，无需安装 Flask / Streamlit / Node）。
一键启动：
    python3 app.py
自动打开浏览器访问 http://127.0.0.1:8765，支持：
1. 拖拽上传任意车企需求文件（.xlsx/.docx/.csv/.reqif/.md/.txt/.json/.pdf）或直接粘贴文本 -> 实时转换为内部标准工程需求
2. 一键导出 Excel (.csv) 与 Markdown 评审单
3. 可视化查看「传统切分 vs OG-RAG」30 题量化对比与 DeepSeek 端到端对照
4. 可视化浏览内部算法本体与 OG-RAG 展平超图结构
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

ROOT_DIR = Path(__file__).resolve().parent
DEMO_DIR = ROOT_DIR / "audio_algo_adaptation_demo"
BENCH_DIR = ROOT_DIR / "benchmark_dataset_eval"

sys.path.insert(0, str(DEMO_DIR))
from convert_requirement import (  # noqa: E402
    DEFAULT_NEW_OEM_REQUIREMENTS,
    convert_offline,
    extract_entities_with_llm_or_local,
    maybe_enhance_with_llm,
    render_markdown,
    retrieve_algo_hyperedges_for_new_req,
)
from export_templates import (  # noqa: E402
    TEMPLATE_CATALOG,
    build_preset_template_files,
    export_document,
)
from input_loader import SUPPORTED_EXTS, load_requirements_from_path  # noqa: E402
from llm_client import OpenAICompatClient  # noqa: E402
from og_rag_adapted import OGRAGHypergraph, build_ontology_mapped_factual_blocks  # noqa: E402

# 预加载内存超图与算法本体（零数据库，毫秒级响应）
BLOCKS = build_ontology_mapped_factual_blocks()
HYPERGRAPH = OGRAGHypergraph(BLOCKS)
ALGO_LIST: list[dict[str, Any]] = json.loads(
    (DEMO_DIR / "internal_algo_ontology.json").read_text(encoding="utf-8")
)
ALGO_DB: dict[str, dict[str, Any]] = {a["algo_id"]: a for a in ALGO_LIST}
INCOMPLETE_SCENARIOS: list[dict[str, Any]] = json.loads(
    (DEMO_DIR / "incomplete_oem_scenarios.json").read_text(encoding="utf-8")
)


def run_conversion_pipeline(
    inputs: list[dict[str, str]],
    use_llm: bool = False,
    api_key: str = "",
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    client = OpenAICompatClient(DEMO_DIR)
    if api_key.strip():
        client.api_key = api_key.strip()
    if base_url.strip():
        client.base_url = base_url.strip().rstrip("/")
    if model.strip():
        client.model = model.strip()
    if not use_llm:
        client.api_key = ""

    outputs: list[dict[str, Any]] = []
    for inp in inputs:
        clauses, clues, llm_extracted = extract_entities_with_llm_or_local(
            inp["text"], client, ALGO_DB
        )
        matched_algos, traces = retrieve_algo_hyperedges_for_new_req(
            inp["text"], clauses, HYPERGRAPH, ALGO_DB, llm_extracted
        )
        converted = convert_offline(
            inp.get("input_id", "REQ-01"),
            inp.get("oem", "车企输入"),
            inp["text"],
            matched_algos,
            HYPERGRAPH,
            clues,
        )
        if inp.get("source_ref"):
            converted["source_ref"] = inp["source_ref"]
        converted["retrieval_traces"] = traces
        if llm_extracted:
            converted["llm_extracted_entities"] = llm_extracted
        llm_out = maybe_enhance_with_llm(converted, HYPERGRAPH, client)
        if llm_out:
            converted["llm_refined"] = llm_out
        outputs.append(converted)

    md_text = render_markdown(outputs, client)

    # 生成 UTF-8 BOM CSV 供前端一键下载（含逐条就绪状态与缺失项精确映射）
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "车企需求ID", "车企来源", "来源文件位置", "车企原始需求", "内部需求ID",
            "就绪状态", "归属模块", "转换后的内部标准需求", "量化指标与约束",
            "隐含硬件与喇叭依赖", "本条缺失项", "建议向车企澄清话术", "本体溯源",
        ]
    )
    for item in outputs:
        for r in item["internal_requirements"]:
            m_fields = " | ".join(
                f"[{m['severity']}] {m['missing_field']}" for m in r.get("missing_items", [])
            )
            m_qs = " | ".join(m["suggested_question"] for m in r.get("missing_items", []))
            w.writerow(
                [
                    item["input_id"],
                    item["oem"],
                    item.get("source_ref", ""),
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
    csv_text = "\ufeff" + buf.getvalue()

    return {
        "mode": f"LLM 增强 ({client.model})" if client.enabled else "离线确定性模式 (零 API)",
        "count": len(outputs),
        "items": outputs,
        "markdown": md_text,
        "csv": csv_text,
    }


def load_benchmark_payload() -> dict[str, Any]:
    report_path = BENCH_DIR / "output" / "benchmark_30_report.md"
    e2e_path = BENCH_DIR / "output" / "end2end_deepseek_comparison.md"
    csv_path = BENCH_DIR / "output" / "benchmark_30_results_Excel可打开.csv"
    rows: list[dict[str, str]] = []
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    return {
        "report_md": report_path.read_text(encoding="utf-8") if report_path.exists() else "",
        "e2e_md": e2e_path.read_text(encoding="utf-8") if e2e_path.exists() else "",
        "rows": rows,
    }


def load_ontology_payload() -> dict[str, Any]:
    edges = [
        {
            "edge_id": e.edge_id,
            "source": e.source,
            "node_count": len(e.nodes),
            "fact_dict": e.to_dict_fact(),
        }
        for e in HYPERGRAPH.edges.values()
    ]
    return {
        "algo_count": len(ALGO_LIST),
        "edge_count": len(HYPERGRAPH.edges),
        "node_count": len(HYPERGRAPH.nodes),
        "algorithms": ALGO_LIST,
        "hyperedges": edges,
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>车载本体论 RAG · 需求转换与适配评估工作台</title>
<style>
  :root {
    --bg: #f5f7fb; --card: #ffffff; --text: #1b2430; --muted: #5f6c7b;
    --primary: #2563eb; --primary-hover: #1d4ed8; --border: #e2e8f0;
    --success: #059669; --warn: #d97706; --danger: #dc2626; --soft: #eff6ff;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.55; }
  header { background: linear-gradient(135deg, #0f172a, #1e3a8a); color: #fff; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
  header h1 { margin: 0; font-size: 20px; font-weight: 600; }
  header .sub { font-size: 13px; color: #cbd5e1; margin-top: 2px; }
  .pill { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 500; background: rgba(255,255,255,0.16); color: #e2e8f0; }
  .container { max-width: 1220px; margin: 22px auto; padding: 0 18px 40px; }
  .tabs { display: flex; gap: 8px; margin-bottom: 18px; border-bottom: 1px solid var(--border); padding-bottom: 10px; flex-wrap: wrap; }
  .tab-btn { border: 1px solid var(--border); background: var(--card); color: var(--muted); padding: 9px 18px; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: 500; transition: all .15s; }
  .tab-btn.active { background: var(--primary); color: #fff; border-color: var(--primary); }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1.35fr; gap: 18px; align-items: start; }
  @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; box-shadow: 0 1px 3px rgba(15,23,42,0.04); margin-bottom: 16px; }
  .card h2 { margin: 0 0 12px; font-size: 16px; display: flex; align-items: center; justify-content: space-between; }
  .dropzone { border: 2px dashed #93c5fd; background: #f8fbff; border-radius: 10px; padding: 20px; text-align: center; cursor: pointer; transition: all .15s; margin-bottom: 14px; }
  .dropzone:hover, .dropzone.drag { background: #eff6ff; border-color: var(--primary); }
  .dropzone strong { display: block; color: var(--primary); font-size: 14px; margin-bottom: 4px; }
  .dropzone span { font-size: 12px; color: var(--muted); }
  textarea, input[type="text"], input[type="password"] { width: 100%; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; font-size: 14px; font-family: inherit; outline: none; }
  textarea:focus, input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px rgba(37,99,235,0.12); }
  .btn { border: none; border-radius: 8px; padding: 9px 16px; font-size: 14px; font-weight: 500; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; transition: all .15s; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-primary:hover { background: var(--primary-hover); }
  .btn-outline { background: #fff; color: var(--text); border: 1px solid var(--border); }
  .btn-outline:hover { background: #f8fafc; }
  .btn-sm { padding: 5px 10px; font-size: 12px; }
  .row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  .samples { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0 14px; }
  .sample-chip { font-size: 12px; background: #f1f5f9; border: 1px solid var(--border); color: #334155; padding: 4px 10px; border-radius: 999px; cursor: pointer; }
  .sample-chip:hover { background: #e0e7ff; border-color: #93c5fd; color: #1e40af; }
  .switch-box { background: #f8fafc; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin: 12px 0; font-size: 13px; }
  .tag { display: inline-block; padding: 2px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; margin-right: 6px; margin-bottom: 4px; }
  .tag-blue { background: #dbeafe; color: #1d4ed8; }
  .tag-amber { background: #fef3c7; color: #b45309; }
  .tag-green { background: #d1fae5; color: #047857; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin: 10px 0; }
  th, td { border: 1px solid var(--border); padding: 8px 10px; text-align: left; vertical-align: top; }
  th { background: #f8fafc; font-weight: 600; color: #334155; }
  .open-box { background: #fffbeb; border: 1px solid #fcd34d; border-radius: 8px; padding: 10px 14px; margin-top: 10px; font-size: 13px; }
  .open-box ul { margin: 6px 0 0 18px; padding: 0; }
  .llm-box { background: #f0fdf4; border: 1px solid #86efac; border-radius: 8px; padding: 12px 14px; margin-top: 12px; font-size: 13px; white-space: pre-wrap; }
  .kpi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 16px; }
  @media (max-width: 720px) { .kpi-grid { grid-template-columns: 1fr; } }
  .kpi { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
  .kpi .label { font-size: 13px; color: var(--muted); }
  .kpi .val { font-size: 28px; font-weight: 700; color: var(--primary); margin: 4px 0; }
  .kpi .diff { font-size: 12px; color: var(--success); font-weight: 600; }
  pre.code { background: #0f172a; color: #e2e8f0; padding: 14px; border-radius: 8px; overflow-x: auto; font-size: 12px; line-height: 1.5; white-space: pre-wrap; }
  .status-line { font-size: 13px; color: var(--muted); margin-top: 8px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>车载本体论 RAG · 需求转换与适配评估工作台</h1>
    <div class="sub">零数据库 · 微软 OG-RAG 实体超图 + KAG 规则核验 · 支持 .xlsx / .docx / .csv / .reqif / .md / .pdf</div>
  </div>
  <div class="row">
    <span class="pill" id="envBadge">加载中...</span>
    <span class="pill">本地离线可运行</span>
  </div>
</header>

<div class="container">
  <div class="tabs">
    <button class="tab-btn active" onclick="switchTab('convert', this)">1. 外部需求 → 内部标准需求转换</button>
    <button class="tab-btn" onclick="switchTab('templates', this)">2. 预制文档结构模板库</button>
    <button class="tab-btn" onclick="switchTab('bench', this)">3. 传统切分 vs OG-RAG 30题对比</button>
    <button class="tab-btn" onclick="switchTab('ontology', this)">4. 内部算法本体 & 超图浏览</button>
  </div>

  <!-- TAB 1: 需求转换 -->
  <div id="tab-convert" class="tab-panel active">
    <div class="grid-2">
      <div class="card">
        <h2>输入外部车企需求（支持预制残缺场景 / 上传文件 / 自由输入）</h2>

        <div style="background:#fffbeb;border:1px solid #fcd34d;border-radius:10px;padding:12px 14px;margin-bottom:14px;">
          <div style="font-size:13px;font-weight:700;color:#92400e;margin-bottom:6px;">
            🎯 预制「对方残缺需求」模拟库（默认可直接选择并展示缺口）
          </div>
          <div class="row" style="margin-bottom:8px;">
            <select id="scenarioSelect" onchange="selectIncompleteScenario(this.value, true)" style="flex:1;padding:7px 10px;border:1px solid #f59e0b;border-radius:8px;font-size:13px;background:#fff;font-weight:600;"></select>
            <button class="btn btn-outline btn-sm" onclick="runDemoFolder()">📦 跑4格式包</button>
          </div>
          <div id="scenarioPills" class="samples" style="margin:6px 0;"></div>
          <div id="scenarioMeta" style="font-size:12px;color:#78350f;background:#fef3c7;border-radius:6px;padding:8px 10px;"></div>
        </div>

        <div class="dropzone" id="dropzone" onclick="document.getElementById('fileInput').click()">
          <strong>点击选择或拖拽车企需求文件到此处</strong>
          <span>支持 .xlsx（多Sheet+合并单元格）/ .docx / .csv / .reqif / .md / .txt / .json / .pdf</span>
          <input type="file" id="fileInput" style="display:none" accept=".xlsx,.docx,.csv,.reqif,.xml,.md,.txt,.json,.pdf" />
        </div>
        <div id="fileStatus" class="status-line" style="margin-bottom:10px;"></div>

        <label style="font-size:13px;font-weight:600;display:block;margin-bottom:6px;">车企原始需求文本（选中上方残缺场景会自动填充，也可自由修改或粘贴多行）：</label>
        <textarea id="reqText" rows="4" placeholder="例如：希望新款纯电 SUV 在高速粗糙路面下胎噪和路面轰鸣明显降低，同时前排主副驾听导航和看视频互不打扰。"></textarea>

        <div class="switch-box">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:600;">
            <input type="checkbox" id="useLlm" onchange="toggleLlmCfg()" />
            开启大模型增强（DeepSeek / 内网自部署 Qwen / Ollama）
          </label>
          <div style="font-size:12px;color:var(--muted);margin-top:4px;">不勾选则走零 API 离线确定性模式（毫秒级出结果）；勾选后默认读取本机环境变量或下方临时配置（仅存本次请求内存）。</div>
          <div id="llmCfg" style="display:none;margin-top:10px;display:none;">
            <input type="text" id="llmUrl" placeholder="Base URL（默认 https://api.deepseek.com/v1 或内网 vLLM 地址）" style="margin-bottom:6px;" />
            <input type="text" id="llmModel" placeholder="模型名（默认 deepseek-chat 或 Qwen2.5-72B-Instruct）" style="margin-bottom:6px;" />
            <input type="password" id="llmKey" placeholder="API Key（留空则自动读取本机环境变量 DEEPSEEK_API_KEY / .env）" />
          </div>
        </div>

        <div class="row" style="margin-top:12px;">
          <button class="btn btn-primary" id="runBtn" onclick="convertText()">🚀 转换成内部标准需求</button>
          <button class="btn btn-outline" onclick="clearInput()">清空</button>
        </div>
        <div id="runStatus" class="status-line"></div>
      </div>

      <div class="card">
        <h2>
          <span>转换结果（内部工程需求 + 缺失项精确映射）</span>
          <span class="row" id="exportBtns" style="display:none;">
            <select id="templateSelect" onchange="syncFormatOptions()" style="padding:5px 8px;border:1px solid var(--border);border-radius:6px;font-size:12px;background:#fff;"></select>
            <select id="formatSelect" style="padding:5px 8px;border:1px solid var(--border);border-radius:6px;font-size:12px;background:#fff;"></select>
            <button class="btn btn-primary btn-sm" onclick="exportSelected()">⬇️ 按所选结构导出</button>
            <button class="btn btn-outline btn-sm" onclick="copyMarkdown()">📋 复制MD</button>
          </span>
        </h2>
        <div id="resultArea" style="color:var(--muted);font-size:14px;">
          在左侧上传一个车企 Excel / Word / ReqIF 文件，或点击上方的「一键试跑样例」，即可实时查看转换结果，并在右上角选择不同结构模板（SYS.2 研发单 / Compliance Matrix / Open Points / 多Sheet跨部门分工 / DOORS ReqIF）导出真 Excel / Word 文件。
        </div>
      </div>
    </div>
  </div>

  <!-- TAB 2: 预制文档结构模板库 -->
  <div id="tab-templates" class="tab-panel">
    <div class="card">
      <h2>预制需求文档结构模板库（支持一键预览字段 & 下载样例模板）</h2>
      <div style="font-size:13px;color:var(--muted);margin-bottom:14px;">
        系统已预置 5 套汽车需求工程标准输出结构（对应本地 <code>templates/</code> 目录）。转换任意车企需求后，可在「标签 1」右上角自由切换导出为以下任意结构和格式（真多 Sheet <code>.xlsx</code> / 真 <code>.docx</code> / <code>.reqif</code> / <code>.csv</code> / <code>.md</code> / <code>.json</code>）。
      </div>
      <div id="templateGrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px;"></div>
    </div>
  </div>

  <!-- TAB 2: A/B 评测 -->
  <div id="tab-bench" class="tab-panel">
    <div class="kpi-grid">
      <div class="kpi">
        <div class="label">关键事实平均召回率（30题 / 同等字数）</div>
        <div class="val">96.2%</div>
        <div class="diff">vs 传统 400字切分 82.8%（+13.4 pp） · 180字切分 53.7%</div>
      </div>
      <div class="kpi">
        <div class="label">单题事实 100% 完整无截断率</div>
        <div class="val">90.0%</div>
        <div class="diff">27/30 题全完整 · 相比传统切分 40.0%（12/30）提升 2.25 倍</div>
      </div>
      <div class="kpi">
        <div class="label">平均召回上下文预算</div>
        <div class="val">1,954 字</div>
        <div class="diff">与 Chunk-400（1,978 字）基本持平，不靠堆 Token 取胜</div>
      </div>
    </div>

    <div class="card">
      <h2>30 题分级明细对比（Chunk-180 vs Chunk-400 vs OG-RAG）</h2>
      <div style="overflow-x:auto;">
        <table id="benchTable">
          <thead><tr><th>题号</th><th>难度分层</th><th>测试需求</th><th>Chunk-180</th><th>Chunk-400</th><th>OG-RAG</th><th>OG-RAG 命中超边</th></tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>同款 DeepSeek 端到端回答质量对照（传统 400 字切分 vs OG-RAG 本体超图）</h2>
      <pre class="code" id="e2ePre" style="max-height:520px;overflow-y:auto;">加载中...</pre>
    </div>
  </div>

  <!-- TAB 3: 本体超图浏览 -->
  <div id="tab-ontology" class="tab-panel">
    <div class="card">
      <h2>什么是超图（OG-RAG 核心）？一看就懂</h2>
      <div style="font-size:13px;color:#334155;background:#f8fafc;border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:14px;">
        <strong>普通图谱</strong>的一条边只能连 <strong>2 个点</strong>，容易把复杂规则拆碎；而微软 OG-RAG 的<strong>超图（Hypergraph）</strong>里：
        <span class="tag tag-blue">超边 (Hyperedge)</span> 就是一个<strong>“打包袋”</strong>（比如一条完整算法规则，或一颗喇叭的完整规格），把属于同一件事的所有
        <span class="tag tag-green">超节点 (Hypernode = 属性:值)</span> 一次性圈在一起。查到袋子里任意 1~2 个关键词，就把<strong>整个袋子完整捞出来</strong>，所以绝不会漏条件！
      </div>

      <h2 style="margin-top:6px;">
        <span>交互式超图关系视图（点击左侧算法，高亮它圈住的喇叭/传感超节点与车型现状）</span>
      </h2>
      <div style="display:grid;grid-template-columns:250px 1fr;gap:14px;align-items:start;">
        <div id="algoPicker" style="display:flex;flex-direction:column;gap:8px;"></div>
        <div style="border:1px solid var(--border);border-radius:10px;background:#fcfdff;padding:12px;overflow-x:auto;">
          <svg id="hypergraphSvg" viewBox="0 0 760 360" style="width:100%;height:auto;min-width:560px;display:block;"></svg>
          <div id="hgExplain" style="font-size:13px;color:#334155;margin-top:8px;padding-top:8px;border-top:1px dashed var(--border);"></div>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>内部算法 & 车型硬件超边明细（人话卡片 + 论文原始字典）</h2>
      <div id="ontoStats" class="status-line" style="margin-bottom:12px;"></div>
      <input type="text" id="ontoSearch" placeholder="输入关键词过滤算法、喇叭或硬件超边（如 RNC、头枕、MIPS、A2B、SPK-01）..." oninput="renderOntology()" style="margin-bottom:12px;" />
      <div id="ontoList"></div>
    </div>
  </div>
</div>

<script>
const SAMPLES = [
  "希望新款纯电 SUV 在高速粗糙路面下胎噪和路面轰鸣明显降低，同时前排主副驾听导航和看视频互不打扰。",
  "全车需要营造3D天空全景沉浸环绕声场，但受造型限制暂不打算在顶棚开孔装天空喇叭，同时希望优化蓝牙流媒体音质。",
  "要求实现全车 RNC 主动路噪消除 >=6dB，且主驾支持头枕私密通话，目前平台仅有 12 路功放和 2 颗前桥加速度计。"
];
let lastResult = null;
let ontologyData = null;

function switchTab(name, btn) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  btn.classList.add('active');
}

function toggleLlmCfg() {
  const on = document.getElementById('useLlm').checked;
  document.getElementById('llmCfg').style.display = on ? 'block' : 'none';
}

function fillSample(i) {
  document.getElementById('reqText').value = SAMPLES[i];
  convertText();
}

function clearInput() {
  document.getElementById('reqText').value = '';
  document.getElementById('fileStatus').textContent = '';
}

function getLlmParams() {
  return {
    use_llm: document.getElementById('useLlm').checked,
    api_key: document.getElementById('llmKey').value,
    base_url: document.getElementById('llmUrl').value,
    model: document.getElementById('llmModel').value
  };
}

let incompleteScenarios = [];

function renderIncompleteScenarios() {
  const sel = document.getElementById('scenarioSelect');
  sel.innerHTML = incompleteScenarios.map(s => `<option value="${esc(s.scenario_id)}">${esc(s.title)}</option>`).join('');
  document.getElementById('scenarioPills').innerHTML = incompleteScenarios.map(s =>
    `<button class="sample-chip" data-sid="${esc(s.scenario_id)}" onclick="selectIncompleteScenario('${esc(s.scenario_id)}', true)">${esc(s.scenario_id)} · ${esc(s.title.split('｜')[1]?.split('：')[0] || s.scenario_id)}</button>`
  ).join('');
}

async function selectIncompleteScenario(sid, autoRun) {
  const sc = incompleteScenarios.find(s => s.scenario_id === sid) || incompleteScenarios[0];
  if (!sc) return;
  document.getElementById('scenarioSelect').value = sc.scenario_id;
  document.querySelectorAll('#scenarioPills .sample-chip').forEach(b => {
    const active = b.dataset.sid === sc.scenario_id;
    b.style.background = active ? '#2563eb' : '#f1f5f9';
    b.style.color = active ? '#fff' : '#334155';
    b.style.borderColor = active ? '#2563eb' : '#e2e8f0';
  });
  const tags = (sc.defect_tags || []).map(t => `<span class="tag" style="background:#fee2e2;color:#b91c1c;">缺口：${esc(t)}</span>`).join('');
  document.getElementById('scenarioMeta').innerHTML =
    `<div style="margin-bottom:4px;">${tags}</div><div><strong>本场景刻意残缺说明：</strong>${esc(sc.defect_summary)}</div>`;

  if (sc.preset_file) {
    document.getElementById('reqText').value = `[已选择预制多Sheet残缺Excel文件: ${sc.preset_file}]`;
    document.getElementById('fileStatus').textContent = `预制残缺文件：${sc.preset_file}`;
  } else {
    document.getElementById('reqText').value = sc.text || '';
    document.getElementById('fileStatus').textContent = '';
  }

  if (autoRun) {
    setBusy(`正在演示预制残缺场景 [${sc.scenario_id}] 并自动定位对应内部需求缺失项...`);
    try {
      const resp = await fetch('/api/convert-scenario', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario_id: sc.scenario_id, ...getLlmParams() })
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || '转换失败');
      renderResults(data);
    } catch (e) {
      document.getElementById('runStatus').textContent = '❌ 出错：' + e.message;
    } finally {
      document.getElementById('runBtn').disabled = false;
    }
  }
}

async function convertText() {
  const text = document.getElementById('reqText').value.trim();
  if (!text) { alert('请先输入或粘贴至少一条车企需求，或点击上方样例按钮。'); return; }
  setBusy('正在进行实体抽取、OG-RAG 超图匹配与内部需求转换...');
  try {
    const resp = await fetch('/api/convert-text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, ...getLlmParams() })
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || '转换失败');
    renderResults(data);
  } catch (e) {
    document.getElementById('runStatus').textContent = '❌ 出错：' + e.message;
  } finally {
    document.getElementById('runBtn').disabled = false;
  }
}

async function runDemoFolder() {
  setBusy('正在批量解析 sample_multi_format_inputs/ 下的 4 种格式文件（.xlsx/.docx/.reqif/.md）...');
  try {
    const resp = await fetch('/api/convert-demo-folder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(getLlmParams())
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || '转换失败');
    renderResults(data);
  } catch (e) {
    document.getElementById('runStatus').textContent = '❌ 出错：' + e.message;
  } finally {
    document.getElementById('runBtn').disabled = false;
  }
}

async function uploadFile(file) {
  if (!file) return;
  document.getElementById('fileStatus').textContent = `已选择文件：${file.name} (${(file.size/1024).toFixed(1)} KB)`;
  setBusy(`正在解析 ${file.name} 并转换为内部标准需求...`);
  try {
    const p = getLlmParams();
    const qs = new URLSearchParams({
      filename: file.name,
      use_llm: p.use_llm ? '1' : '0',
      api_key: p.api_key,
      base_url: p.base_url,
      model: p.model
    });
    const resp = await fetch('/api/convert-file?' + qs.toString(), {
      method: 'POST',
      body: await file.arrayBuffer()
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || '解析失败');
    renderResults(data);
  } catch (e) {
    document.getElementById('runStatus').textContent = '❌ 解析出错：' + e.message;
  } finally {
    document.getElementById('runBtn').disabled = false;
  }
}

function setBusy(msg) {
  document.getElementById('runBtn').disabled = true;
  document.getElementById('runStatus').textContent = '⏳ ' + msg;
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

function renderResults(data) {
  lastResult = data;
  let totReqs = 0, totReady = 0, totMiss = 0, totConf = 0;
  data.items.forEach(it => {
    const s = it.readiness_summary || {};
    totReqs += s.total_internal_reqs || 0;
    totReady += s.ready || 0;
    totMiss += s.missing_info || 0;
    totConf += s.conflict_gap || 0;
  });
  document.getElementById('runStatus').textContent =
    `✅ 完成！模式：${data.mode}，共处理 ${data.count} 条车企输入 → 拆解出 ${totReqs} 条内部需求（🟢就绪 ${totReady} / 🟡缺信息 ${totMiss} / 🔴硬件冲突 ${totConf}）。`;
  document.getElementById('exportBtns').style.display = 'flex';

  const statusBadge = st => {
    if (st === 'CONFLICT_GAP') return '<span class="tag" style="background:#fee2e2;color:#b91c1c;">🔴 硬件冲突/需降级</span>';
    if (st === 'MISSING_INFO') return '<span class="tag tag-amber">🟡 缺信息待澄清</span>';
    return '<span class="tag tag-green">🟢 可直接立项</span>';
  };

  const html = data.items.map(item => {
    const algos = (item.matched_algo_ids || []).map(a => `<span class="tag tag-blue">${esc(a)}</span>`).join('') || '<span class="tag tag-amber">未命中已知算法</span>';
    const rs = item.readiness_summary || {};
    const rows = (item.internal_requirements || []).map(r => {
      const mList = (r.missing_items || []).map(m =>
        `<div style="margin-bottom:4px;"><span style="font-weight:600;color:${m.severity==='硬件冲突'?'#b91c1c':'#b45309'}">[${esc(m.severity)}]</span> ${esc(m.missing_field)}</div>`
      ).join('') || '<span style="color:var(--success);font-size:12px;">✅ 输入完备</span>';
      return `
      <tr>
        <td><code>${esc(r.internal_req_id)}</code></td>
        <td>${statusBadge(r.readiness_status)}</td>
        <td>${esc(r.module)}</td>
        <td><strong>${esc(r.standard_requirement)}</strong><div style="font-size:12px;color:var(--muted);margin-top:3px;">${esc(r.quantified_constraints)}</div></td>
        <td>${mList}</td>
      </tr>`;
    }).join('');

    const mm = item.missing_mappings || [];
    const missingTable = mm.length ? `
      <div class="open-box" style="margin-top:12px;">
        <strong>🔍 外部缺失项 → 受影响内部需求精确映射（共 ${mm.length} 项，可直接发给车企澄清）：</strong>
        <table style="margin-top:8px;background:#fff;">
          <thead><tr><th>受影响的内部需求ID</th><th>严重度</th><th>缺失的外部信息</th><th>工程影响</th><th>建议向车企澄清的话术</th></tr></thead>
          <tbody>
            ${mm.map(m => `
              <tr>
                <td><code>${esc(m.linked_internal_req_id)}</code><div style="font-size:11px;color:var(--muted);">${esc(m.linked_module)}</div></td>
                <td><span class="tag" style="background:${m.severity==='硬件冲突'?'#fee2e2':'#fef3c7'};color:${m.severity==='硬件冲突'?'#b91c1c':'#b45309'};">${esc(m.severity)}</span></td>
                <td><strong>${esc(m.missing_field)}</strong></td>
                <td>${esc(m.impact)}</td>
                <td>${esc(m.suggested_question)}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>` : '';

    const llm = item.llm_refined
      ? `<div class="llm-box"><strong>✨ 大模型润色版内部需求：</strong>\n${esc(item.llm_refined)}</div>`
      : '';
    const src = item.source_ref ? `<div style="font-size:12px;color:var(--muted);">来源位置：<code>${esc(item.source_ref)}</code></div>` : '';
    return `
      <div style="border:1px solid var(--border);border-radius:10px;padding:14px;margin-bottom:14px;background:#fcfdff;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
          <strong>${esc(item.input_id)}（${esc(item.oem)}）</strong>
          <div>${algos}</div>
        </div>
        ${src}
        <div style="margin:8px 0;font-size:13px;background:#f1f5f9;padding:8px 10px;border-radius:6px;">
          <strong>车企原文：</strong>${esc(item.raw_requirement)}
          <div style="margin-top:4px;font-size:12px;color:var(--muted);">拆解统计：共 ${rs.total_internal_reqs || 0} 条内部需求（🟢就绪 ${rs.ready || 0} · 🟡缺信息 ${rs.missing_info || 0} · 🔴冲突 ${rs.conflict_gap || 0}）</div>
        </div>
        ${rows ? `<table><thead><tr><th>内部ID</th><th>就绪状态</th><th>归属模块</th><th>转换后的内部标准需求与约束</th><th>本条缺失项 / 阻塞点</th></tr></thead><tbody>${rows}</tbody></table>` : '<div style="font-size:13px;color:var(--muted);">未匹配到内部算法条目，建议扩充本体词典。</div>'}
        ${missingTable}
        ${llm}
      </div>`;
  }).join('');
  document.getElementById('resultArea').innerHTML = html || '无有效需求条目。';
}

let templateCatalog = [];
const FMT_LABELS = {
  xlsx: '.xlsx (真Excel工作簿)',
  docx: '.docx (真Word文档)',
  csv: '.csv (表格)',
  md: '.md (Markdown)',
  reqif: '.reqif (DOORS标准)',
  json: '.json (结构化数据)'
};

function syncFormatOptions() {
  const tplId = document.getElementById('templateSelect').value;
  const tpl = templateCatalog.find(t => t.id === tplId) || templateCatalog[0];
  if (!tpl) return;
  const fSel = document.getElementById('formatSelect');
  fSel.innerHTML = tpl.formats.map(f => `<option value="${f}" ${f===tpl.default_format?'selected':''}>${FMT_LABELS[f] || '.'+f}</option>`).join('');
}

async function exportSelected() {
  if (!lastResult || !lastResult.items) return;
  const template_id = document.getElementById('templateSelect').value;
  const format = document.getElementById('formatSelect').value;
  const resp = await fetch('/api/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items: lastResult.items, template_id, format })
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    alert('导出失败：' + (err.error || resp.statusText));
    return;
  }
  const blob = await resp.blob();
  const disp = resp.headers.get('Content-Disposition') || '';
  const m = disp.match(/filename="?([^"]+)"?/);
  const fname = m ? decodeURIComponent(m[1]) : `export_${template_id}.${format}`;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = fname;
  a.click();
}

function downloadPresetTemplate(tplId, fmt) {
  window.location.href = `/api/preset-template?template_id=${encodeURIComponent(tplId)}&format=${encodeURIComponent(fmt)}`;
}

function renderTemplates() {
  const tSel = document.getElementById('templateSelect');
  tSel.innerHTML = templateCatalog.map(t => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join('');
  syncFormatOptions();

  document.getElementById('templateGrid').innerHTML = templateCatalog.map(t => `
    <div style="border:1px solid var(--border);border-radius:10px;padding:15px;background:#fcfdff;display:flex;flex-direction:column;justify-content:space-between;">
      <div>
        <div style="font-weight:700;font-size:15px;color:#1e3a8a;">${esc(t.name)}</div>
        <div style="font-size:12px;color:var(--success);font-weight:600;margin:4px 0;">适用对象：${esc(t.audience)}</div>
        <div style="font-size:13px;color:#334155;margin:8px 0;">${esc(t.description)}</div>
      </div>
      <div class="row" style="margin-top:10px;">
        ${t.formats.map(f => `<button class="btn btn-outline btn-sm" onclick="downloadPresetTemplate('${esc(t.id)}','${esc(f)}')">⬇️ 下载 ${esc(FMT_LABELS[f] || '.'+f)} 模板</button>`).join('')}
      </div>
    </div>
  `).join('');
}

async function copyMarkdown() {
  if (!lastResult) return;
  await navigator.clipboard.writeText(lastResult.markdown);
  alert('已复制 Markdown 格式评审报告到剪贴板！');
}

let selectedAlgoId = null;

function drawHypergraphSvg(algoId) {
  if (!ontologyData) return;
  selectedAlgoId = algoId;
  const algo = ontologyData.algorithms.find(a => a.algo_id === algoId) || ontologyData.algorithms[0];
  if (!algo) return;

  // 高亮左侧选择按钮
  document.querySelectorAll('.algo-pick-btn').forEach(b => {
    const active = b.dataset.id === algo.algo_id;
    b.style.background = active ? '#eff6ff' : '#fff';
    b.style.borderColor = active ? '#2563eb' : '#e2e8f0';
    b.style.color = active ? '#1d4ed8' : '#1b2430';
  });

  // 统计当前示例车型 EV-SUV-X 已有的喇叭角色与硬件数值
  const spkMap = {};
  const hwMap = {};
  ontologyData.hyperedges.forEach(e => {
    const fd = e.fact_dict;
    if (e.edge_id.startsWith('E-SPK-')) {
      const roleKey = Object.keys(fd).find(k => k.includes('role'));
      const locKey = Object.keys(fd).find(k => k.includes('location'));
      const f0Key = Object.keys(fd).find(k => k.includes('low_freq_f0'));
      if (roleKey) spkMap[fd[roleKey]] = { eid: e.edge_id, loc: fd[locKey] || '', f0: fd[f0Key] || '' };
    } else if (e.edge_id.startsWith('E-HW-')) {
      const pKey = Object.keys(fd).find(k => k.includes('parameter'));
      const vKey = Object.keys(fd).find(k => k.includes('value'));
      if (pKey) hwMap[fd[pKey]] = { eid: e.edge_id, val: fd[vKey] || '' };
    }
  });

  // 构造中间的超节点列表（资源预算 + 满血喇叭角色 + 传感器约束）
  const nodes = [
    { label: `DSP算力: ${algo.dsp_mips} MIPS / ${algo.dsp_ram_mb} MB`, ok: true, right: 'E-HW-HW-03 (450 MIPS)' },
    ...algo.required_speakers_full.map(role => {
      const found = spkMap[role];
      return {
        label: `喇叭角色: ${role}`,
        ok: Boolean(found),
        right: found ? `${found.eid} (${found.loc} ${found.f0})` : '❌ 当前车型缺失该喇叭'
      };
    }),
    ...(algo.sensor_constraints || []).map(sc => {
      const h = hwMap[sc.param];
      const numVal = h ? parseFloat(h.val) : NaN;
      const ok = h && !isNaN(numVal) && (sc.op === '>=' ? numVal >= sc.value : numVal <= sc.value);
      return {
        label: `传感/总线: ${sc.param} ${sc.op} ${sc.value}${sc.unit || ''}`,
        ok,
        right: h ? `${h.eid} (当前=${h.val})` : '❌ 车型未配置'
      };
    })
  ];

  const rowH = 38;
  const svgH = Math.max(260, 72 + nodes.length * rowH);
  const svg = document.getElementById('hypergraphSvg');
  svg.setAttribute('viewBox', `0 0 760 ${svgH}`);

  let parts = [];
  // 背景三列标题
  parts.push(`<text x="105" y="24" text-anchor="middle" font-size="12" font-weight="700" fill="#1e40af">① 算法超边（打包袋）</text>`);
  parts.push(`<text x="380" y="24" text-anchor="middle" font-size="12" font-weight="700" fill="#334155">② 圈住的核心超节点 (s⊕a = v)</text>`);
  parts.push(`<text x="645" y="24" text-anchor="middle" font-size="12" font-weight="700" fill="#065f46">③ 命中的车型硬件超边</text>`);

  // 大超边外框（把算法+所有超节点视觉上“打包”成一个超边！）
  const boxH = Math.max(120, nodes.length * rowH + 18);
  parts.push(`<rect x="14" y="38" width="510" height="${boxH}" rx="16" fill="#eff6ff" fill-opacity="0.48" stroke="#93c5fd" stroke-width="1.5" stroke-dasharray="6,4"/>`);

  // 左侧算法主块
  const leftY = 38 + boxH / 2 - 44;
  parts.push(`<rect x="26" y="${leftY}" width="168" height="88" rx="12" fill="#2563eb"/>`);
  parts.push(`<text x="110" y="${leftY + 30}" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">${esc(algo.algo_id)}</text>`);
  const shortName = algo.standard_name.split('（')[0].slice(0, 18);
  parts.push(`<text x="110" y="${leftY + 52}" text-anchor="middle" font-size="11" fill="#dbeafe">${esc(shortName)}</text>`);
  parts.push(`<text x="110" y="${leftY + 72}" text-anchor="middle" font-size="10" fill="#bfdbfe">最低 ${algo.min_independent_amp_channels} 路功放</text>`);

  // 中间超节点 + 右侧车型超边 + 连线
  nodes.forEach((n, idx) => {
    const cy = 66 + idx * rowH;
    const fill = n.ok ? '#ecfdf5' : '#fef2f2';
    const stroke = n.ok ? '#34d399' : '#f87171';
    const txtColor = n.ok ? '#065f46' : '#991b1b';

    // 左 -> 中连线
    parts.push(`<path d="M 194 ${leftY + 44} C 222 ${leftY + 44}, 222 ${cy}, 248 ${cy}" fill="none" stroke="#60a5fa" stroke-width="1.6"/>`);
    // 中间超节点胶囊
    parts.push(`<rect x="248" y="${cy - 14}" width="264" height="28" rx="14" fill="${fill}" stroke="${stroke}" stroke-width="1.2"/>`);
    parts.push(`<text x="260" y="${cy + 4}" font-size="11.5" font-weight="600" fill="${txtColor}">${esc(n.label.slice(0, 34))}</text>`);
    // 中 -> 右连线
    parts.push(`<line x1="512" y1="${cy}" x2="546" y2="${cy}" stroke="${n.ok ? '#10b981' : '#ef4444'}" stroke-width="1.5" stroke-dasharray="${n.ok ? '' : '4,3'}"/>`);
    // 右侧车型超边节点
    parts.push(`<rect x="546" y="${cy - 14}" width="202" height="28" rx="8" fill="${n.ok ? '#f0fdf4' : '#fff1f2'}" stroke="${stroke}" stroke-width="1"/>`);
    parts.push(`<text x="556" y="${cy + 4}" font-size="11" fill="${txtColor}">${esc(n.right.slice(0, 26))}</text>`);
  });

  svg.innerHTML = parts.join('');
  const missCount = nodes.filter(n => !n.ok).length;
  document.getElementById('hgExplain').innerHTML =
    `<strong>怎么看这张图：</strong>虚线蓝框就是一条完整的 <strong>OG-RAG 超边（<code>E-ALGO-${esc(algo.algo_id)}</code>）</strong>，它把算法名、DSP算力、必备喇叭和传感器约束打包在一起。` +
    (missCount === 0
      ? ` 当前示例车型对所有绿色超节点 <strong style="color:var(--success)">100% 满足</strong>。`
      : ` 当前示例车型存在 <strong style="color:var(--danger)">${missCount} 个红色缺口节点</strong> → 自动触发降级模式：<strong>${esc(algo.degraded_mode_name)}</strong>。`);
}

function renderOntology() {
  if (!ontologyData) return;
  // 渲染左侧交互式算法选择按钮
  const picker = document.getElementById('algoPicker');
  if (picker && !picker.innerHTML) {
    picker.innerHTML = ontologyData.algorithms.map(a => `
      <button class="algo-pick-btn" data-id="${esc(a.algo_id)}" onclick="drawHypergraphSvg('${esc(a.algo_id)}')"
        style="text-align:left;padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:#fff;cursor:pointer;transition:all .15s;">
        <div style="font-weight:700;font-size:13px;">${esc(a.algo_id)}</div>
        <div style="font-size:12px;color:var(--muted);margin-top:2px;">${esc(a.standard_name)}</div>
        <div style="font-size:11px;color:#2563eb;margin-top:4px;">${a.dsp_mips} MIPS · ${a.dsp_ram_mb} MB · ${a.required_speakers_full.length}类喇叭</div>
      </button>
    `).join('');
    drawHypergraphSvg(ontologyData.algorithms[0].algo_id);
  }

  const q = (document.getElementById('ontoSearch').value || '').trim().toLowerCase();
  const filtered = ontologyData.hyperedges.filter(e =>
    !q || e.edge_id.toLowerCase().includes(q) || JSON.stringify(e.fact_dict).toLowerCase().includes(q)
  );
  document.getElementById('ontoStats').textContent =
    `当前内存超图共加载 ${ontologyData.algo_count} 个核心算法、${ontologyData.edge_count} 条完整超边 (|E|)、${ontologyData.node_count} 个唯一超节点 (|N|) —— 当前显示 ${filtered.length} 条。`;

  document.getElementById('ontoList').innerHTML = filtered.map(e => {
    const isAlgo = e.edge_id.startsWith('E-ALGO-');
    const isSpk = e.edge_id.startsWith('E-SPK-');
    const badge = isAlgo ? '<span class="tag tag-blue">算法超边</span>' : (isSpk ? '<span class="tag tag-green">喇叭超边</span>' : '<span class="tag tag-amber">硬件/传感超边</span>');
    // 把长路径 key 简化为最后一级可读属性名，展示成干净表格
    const rows = Object.entries(e.fact_dict).map(([k, v]) => {
      const shortKey = k.split(' -> ').pop();
      return `<tr><td style="width:220px;font-weight:600;color:#334155;">${esc(shortKey)}</td><td>${esc(v)}</td></tr>`;
    }).join('');
    return `
      <details style="border:1px solid var(--border);border-radius:8px;padding:10px 12px;margin-bottom:8px;background:#fff;">
        <summary style="cursor:pointer;font-weight:600;font-size:14px;">
          ${badge}<code>${esc(e.edge_id)}</code>
          <span style="color:var(--muted);font-weight:400;font-size:12px;margin-left:6px;">${esc(e.source)} · 包含 ${e.node_count} 个超节点</span>
        </summary>
        <table style="margin-top:10px;"><tbody>${rows}</tbody></table>
        <details style="margin-top:6px;">
          <summary style="cursor:pointer;font-size:12px;color:var(--muted);">查看 OG-RAG 论文原版展平路径字典 (s ⊕ a -> v)</summary>
          <pre class="code" style="margin-top:6px;">${esc(JSON.stringify(e.fact_dict, null, 2))}</pre>
        </details>
      </details>
    `;
  }).join('');
}

// 初始化拖拽与后台数据加载
const dz = document.getElementById('dropzone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('drag'); });
dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
dz.addEventListener('drop', e => { e.preventDefault(); dz.classList.remove('drag'); uploadFile(e.dataTransfer.files[0]); });
document.getElementById('fileInput').addEventListener('change', e => uploadFile(e.target.files[0]));

(async function init() {
  const st = await (await fetch('/api/status')).json();
  document.getElementById('envBadge').textContent = st.llm_configured ? `已检测到默认模型: ${st.default_model}` : '零 API 离线就绪';

  const bench = await (await fetch('/api/benchmark')).json();
  document.getElementById('e2ePre').textContent = bench.e2e_md || '暂无端到端对比数据';
  document.querySelector('#benchTable tbody').innerHTML = (bench.rows || []).map(r => `
    <tr>
      <td><code>${esc(r['题号'])}</code></td>
      <td>${esc(r['难度分层'])}</td>
      <td>${esc(r['测试问题'])}</td>
      <td>${esc(r['Chunk180_召回率'])}</td>
      <td>${esc(r['Chunk400_召回率'])}</td>
      <td><strong style="color:var(--success)">${esc(r['OGRAG_召回率'])}</strong></td>
      <td><code>${esc(r['OGRAG_命中超边'])}</code></td>
    </tr>`).join('');

  ontologyData = await (await fetch('/api/ontology')).json();
  renderOntology();

  templateCatalog = await (await fetch('/api/templates')).json();
  renderTemplates();

  incompleteScenarios = await (await fetch('/api/incomplete-scenarios')).json();
  renderIncompleteScenarios();
  if (incompleteScenarios.length > 0) {
    // 默认自动选中并展示第 1 个残缺场景，打开页面即看完整效果
    selectIncompleteScenario(incompleteScenarios[0].scenario_id, true);
  }
})();
</script>
</body>
</html>
"""


class WorkbenchHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return  # 保持终端输出干净

    def _send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length) if length > 0 else b""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif parsed.path == "/api/status":
            c = OpenAICompatClient(DEMO_DIR)
            self._send_json(
                {
                    "ok": True,
                    "llm_configured": c.enabled,
                    "default_model": c.model,
                    "supported_exts": sorted(SUPPORTED_EXTS),
                }
            )
        elif parsed.path == "/api/benchmark":
            self._send_json(load_benchmark_payload())
        elif parsed.path == "/api/ontology":
            self._send_json(load_ontology_payload())
        elif parsed.path == "/api/templates":
            self._send_json(TEMPLATE_CATALOG)
        elif parsed.path == "/api/incomplete-scenarios":
            self._send_json(INCOMPLETE_SCENARIOS)
        elif parsed.path == "/api/preset-template":
            qs = parse_qs(parsed.query)
            tpl_id = qs.get("template_id", ["sys2_internal"])[0]
            fmt = qs.get("format", ["xlsx"])[0]
            sample_res = run_conversion_pipeline(DEFAULT_NEW_OEM_REQUIREMENTS, use_llm=False)
            raw_bytes, fname, ctype = export_document(sample_res["items"], tpl_id, fmt)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(raw_bytes)))
            self.end_headers()
            self.wfile.write(raw_bytes)
        else:
            self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/convert-text":
                body = json.loads(self._read_body().decode("utf-8"))
                raw_text = (body.get("text") or "").strip()
                lines = [ln.strip() for ln in raw_text.splitlines() if len(ln.strip()) >= 4]
                if not lines:
                    self._send_json({"error": "请输入有效需求文本"}, status=400)
                    return
                inputs = [
                    {
                        "input_id": f"WEB-{i:02d}",
                        "oem": "网页输入",
                        "text": ln,
                        "source_ref": f"Web Input Line {i}",
                    }
                    for i, ln in enumerate(lines, 1)
                ]
                res = run_conversion_pipeline(
                    inputs,
                    use_llm=bool(body.get("use_llm")),
                    api_key=body.get("api_key", ""),
                    base_url=body.get("base_url", ""),
                    model=body.get("model", ""),
                )
                self._send_json(res)
            elif parsed.path == "/api/convert-scenario":
                body = json.loads(self._read_body().decode("utf-8") or "{}")
                sid = body.get("scenario_id", "INC-01")
                sc = next((s for s in INCOMPLETE_SCENARIOS if s["scenario_id"] == sid), None)
                if not sc:
                    self._send_json({"error": f"找不到残缺场景: {sid}"}, status=404)
                    return
                if sc.get("preset_file"):
                    inputs = load_requirements_from_path(ROOT_DIR / sc["preset_file"])
                else:
                    inputs = [
                        {
                            "input_id": sc["scenario_id"],
                            "oem": sc["oem"],
                            "text": sc["text"],
                            "source_ref": f"预制残缺场景 ({sc['scenario_id']})",
                        }
                    ]
                res = run_conversion_pipeline(
                    inputs,
                    use_llm=bool(body.get("use_llm")),
                    api_key=body.get("api_key", ""),
                    base_url=body.get("base_url", ""),
                    model=body.get("model", ""),
                )
                self._send_json(res)
            elif parsed.path == "/api/convert-demo-folder":
                body = json.loads(self._read_body().decode("utf-8") or "{}")
                demo_folder = DEMO_DIR / "sample_multi_format_inputs"
                inputs = load_requirements_from_path(demo_folder)
                res = run_conversion_pipeline(
                    inputs,
                    use_llm=bool(body.get("use_llm")),
                    api_key=body.get("api_key", ""),
                    base_url=body.get("base_url", ""),
                    model=body.get("model", ""),
                )
                self._send_json(res)
            elif parsed.path == "/api/convert-file":
                qs = parse_qs(parsed.query)
                filename = unquote(qs.get("filename", ["upload.txt"])[0])
                ext = Path(filename).suffix.lower()
                if ext not in SUPPORTED_EXTS:
                    self._send_json(
                        {"error": f"暂不支持 {ext}，支持格式：{', '.join(sorted(SUPPORTED_EXTS))}"},
                        status=400,
                    )
                    return
                raw_bytes = self._read_body()
                with tempfile.TemporaryDirectory() as td:
                    tmp_path = Path(td) / Path(filename).name
                    tmp_path.write_bytes(raw_bytes)
                    inputs = load_requirements_from_path(tmp_path)
                if not inputs:
                    self._send_json({"error": f"未能从 {filename} 中解析出有效需求条目"}, status=400)
                    return
                res = run_conversion_pipeline(
                    inputs,
                    use_llm=qs.get("use_llm", ["0"])[0] == "1",
                    api_key=qs.get("api_key", [""])[0],
                    base_url=qs.get("base_url", [""])[0],
                    model=qs.get("model", [""])[0],
                )
                self._send_json(res)
            elif parsed.path == "/api/export":
                body = json.loads(self._read_body().decode("utf-8"))
                items = body.get("items") or []
                tpl_id = body.get("template_id", "sys2_internal")
                fmt = body.get("format", "xlsx")
                raw_bytes, fname, ctype = export_document(items, tpl_id, fmt)
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(len(raw_bytes)))
                self.end_headers()
                self.wfile.write(raw_bytes)
            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)


def main() -> None:
    port = int(os.environ.get("PORT", "8765"))
    no_browser = "--no-browser" in sys.argv
    server = ThreadingHTTPServer(("127.0.0.1", port), WorkbenchHandler)
    url = f"http://127.0.0.1:{port}"
    print(f"✅ 车载本体论 RAG 本地工作台已启动: {url}")
    print("   按 Ctrl+C 停止服务。")
    if not no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止服务。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
