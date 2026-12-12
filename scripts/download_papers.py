#!/usr/bin/env python3
"""
一键从 arXiv 下载本项目调研的 11 篇本体论与图 RAG 论文 PDF 到 papers/ 目录。
"""

from __future__ import annotations

import concurrent.futures
import urllib.request
from pathlib import Path

PAPERS_DIR = Path(__file__).resolve().parent.parent / "papers"

PAPERS = [
    ("2404.16130", "Microsoft_GraphRAG_知识图谱与分层社区摘要_FromLocalToGlobal_2024.pdf"),
    ("2412.15235", "Microsoft_OG-RAG_本体论驱动超图检索_OntologyGrounded_2024.pdf"),
    ("2603.25152", "OMD-GraphRAG_本体引导抽取与多维双通道图检索_OntologyGuided_2026.pdf"),
    ("2409.13731", "AntGroup_KAG_领域本体与逻辑符号知识增强_KnowledgeAugmented_2024.pdf"),
    ("2503.21322", "HyperGraphRAG_多元关系知识超图检索_HypergraphStructured_2025.pdf"),
    ("2502.14802", "OSU_HippoRAG2_类脑记忆与个性化PageRank检索_FromRAGToMemory_2025.pdf"),
    ("2410.05779", "HKU_LightRAG_轻量双层局部与全局图检索_SimpleAndFast_2024.pdf"),
    ("2504.11544", "NodeRAG_异构节点图结构优化检索_HeterogeneousNodes_2025.pdf"),
    ("2510.10114", "LinearRAG_无关系抽取线性三图高效检索_LinearGraph_2025.pdf"),
    ("2501.13956", "Zep_Graphiti_双时态动态知识图谱记忆_TemporalKG_2025.pdf"),
    ("2507.21892", "Graph-R1_端到端强化学习Agentic图检索_AgenticGraphRAG_2025.pdf"),
]


def download_one(item: tuple[str, str]) -> str:
    aid, fname = item
    target = PAPERS_DIR / fname
    if target.exists() and target.stat().st_size > 10000:
        return f"SKIP (已存在): {fname}"
    url = f"https://arxiv.org/pdf/{aid}.pdf"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        target.write_bytes(resp.read())
    return f"OK: {fname}"


def main() -> None:
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for msg in ex.map(download_one, PAPERS):
            print(msg)


if __name__ == "__main__":
    main()
