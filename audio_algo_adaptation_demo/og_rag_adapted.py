#!/usr/bin/env python3
"""
严格对应微软论文 OG-RAG (arXiv:2412.15235) 实现的「Tier-1音响算法适配度」原型：
- Section 4.1.1 (Definition 2): 领域本体 O + 嵌套事实块 F (Ontology-mapped data I = D(O))
- Section 4.1.2 (Algorithm 1 & Definition 3): FLATTEN(F) 将嵌套实体展平为超图 H(I) = (N, E)
  - Hypernode n = (s ⊕ a, v)  即 (展平后的实体属性路径, 具体值)
  - Hyperedge e = {n1, n2, ...} 即 一条自包含、可验证的完整事实块
- Section 4.2.1 (Algorithm 2 Line 7-9): 双通道超节点召回 N(Q) = N_S(Q) ∪ N_V(Q)
  - N_S(Q): 按 Key (s ⊕ a) 相似度召回 top-k
  - N_V(Q): 按 Value (v) 相似度召回 top-k
- Section 4.2.2 (Algorithm 2 Line 10-14): 贪心集合覆盖 (Greedy Set-Cover) 选出最小精准超边集合 C_H(Q)
- Section 4.2.3: 生成论文原版字典格式 Prompt 上下文（零数据库、检索期零 LLM 调用）

说明：本脚本纯 Python 标准库可运行；默认使用轻量字符/词双粒度 TF-IDF 余弦相似度作为嵌入函数 Z，
接入公司内部 Embedding 模型（如 BGE / OpenAI）只需替换 embed_similarity() 即可。
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
IN_DIR = BASE_DIR / "input_oem_tables"
OUT_DIR = BASE_DIR / "output"


# =============================================================================
# 1. 定义领域本体 O (Section 4.1.1) 并构建嵌套 Factual Blocks I = D(O)
# =============================================================================
def build_ontology_mapped_factual_blocks() -> list[dict[str, Any]]:
    """
    将多张车企 CSV 表 + 内部算法本体映射为论文 Definition 2 的嵌套 Factual Blocks (类似 JSON-LD)。
    每个 Factual Block 对应一条完整的业务事实，嵌套结构保留上下级归属关系。
    """
    blocks: list[dict[str, Any]] = []

    # (A) 从 01_车企车型喇叭清单 CSV 映射为嵌套事实块（中英双语本体键名，兼顾工程规范与中文检索）
    with (IN_DIR / "01_车企车型喇叭清单_SpeakerList.csv").open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            blocks.append(
                {
                    "block_id": f"E-SPK-{row['Speaker_ID']}",
                    "source": f"01_车企车型喇叭清单_SpeakerList.csv ({row['Speaker_ID']})",
                    "车型声学配置(VehicleProgram)": {
                        "车型名称(name)": "EV-SUV-X 2027 豪华版",
                        "扬声器喇叭(has_speaker)": {
                            "喇叭单元(SpeakerUnit)": {
                                "编号(speaker_id)": row["Speaker_ID"],
                                "安装位置(location)": row["安装位置"],
                                "声学角色(role)": row["喇叭角色_Role"],
                                "喇叭类型(speaker_type)": row["喇叭类型"],
                                "数量(quantity)": f"{row['数量']} 颗",
                                "阻抗(impedance)": f"{row['阻抗_Ohm']} Ohm",
                                "额定功率(rated_power)": f"{row['额定功率_W']} W",
                                "频响下潜下限(low_freq_f0)": f"{row['频响下限_Hz']} Hz",
                                "驱动方式(drive_mode)": row["驱动方式"],
                                "占用独立功放通道(occupied_amp_channels)": f"{row['占用独立功放通道数']} 路",
                                "工程备注(note)": row["备注"],
                            }
                        },
                    },
                }
            )

    # (B) 从 02_车企功放DSP与传感器配置表 CSV 映射为嵌套事实块
    with (IN_DIR / "02_车企功放DSP与传感器配置表_HW_Sensors.csv").open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            blocks.append(
                {
                    "block_id": f"E-HW-{row['Item_ID']}",
                    "source": f"02_车企功放DSP与传感器配置表_HW_Sensors.csv ({row['Item_ID']})",
                    "车型声学配置(VehicleProgram)": {
                        "车型名称(name)": "EV-SUV-X 2027 豪华版",
                        "硬件与传感器(has_hardware_spec)": {
                            f"{row['类别']}(HardwareItem)": {
                                "参数项(parameter)": row["参数项"],
                                "配置数值(value)": f"{row['数值']} {row['单位']}",
                                "硬件说明(description)": row["说明"],
                            }
                        },
                    },
                }
            )

    # (C) 从 internal_algo_ontology.json 映射为算法本体嵌套事实块
    algos = json.loads((BASE_DIR / "internal_algo_ontology.json").read_text(encoding="utf-8"))
    for algo in algos:
        sensor_reqs = {
            f"传感器约束_{i+1}(sensor_{i+1})": f"{s['param']} {s['op']} {s['value']}{s.get('unit','')} ({s['desc']})"
            for i, s in enumerate(algo.get("sensor_constraints", []))
        }
        blocks.append(
            {
                "block_id": f"E-ALGO-{algo['algo_id']}",
                "source": f"internal_algo_ontology.json ({algo['algo_id']})",
                "音响算法(AudioAlgorithm)": {
                    "算法编号(algo_id)": algo["algo_id"],
                    "算法标准名(standard_name)": algo["standard_name"],
                    "车企别名(oem_aliases)": ", ".join(algo["oem_aliases"]),
                    "算力与通道开销(resource_cost)": {
                        "DSP资源预算(DSPBudget)": {
                            "DSP算力开销(dsp_mips)": f"{algo['dsp_mips']} MIPS",
                            "DSP内存开销(dsp_ram)": f"{algo['dsp_ram_mb']} MB",
                            "最低独立功放通道(min_amp_channels)": f"{algo['min_independent_amp_channels']} 路",
                        }
                    },
                    "喇叭适配规则(adaptation_rule)": {
                        "扬声器拓扑(SpeakerTopology)": {
                            "满血必备喇叭(required_speakers_full)": ", ".join(algo["required_speakers_full"]),
                            "降级最低喇叭(required_speakers_degraded)": ", ".join(algo["required_speakers_degraded"]),
                            "降级适配模式(degraded_mode)": algo["degraded_mode_name"],
                            "降级原因说明(degraded_explanation)": algo["degraded_explanation"],
                            "硬件升级建议(upgrade_suggestion)": algo["upgrade_suggestion"],
                        }
                    },
                    **(
                        {"传感器与总线约束(sensor_requirements)": {"传感规格(SensorSpec)": sensor_reqs}}
                        if sensor_reqs
                        else {}
                    ),
                },
            }
        )

    return blocks


# =============================================================================
# 2. Algorithm 1: FLATTEN(F) — 将嵌套事实块展平为超图 H(I) = (N, E)
# =============================================================================
@dataclass(frozen=True)
class HyperNode:
    """论文 Definition 3: n = (s ⊕ a, v)"""
    key: str    # 展平后的实体属性路径 s ⊕ a
    value: str  # 对应的属性值 v


@dataclass
class HyperEdge:
    """论文 Definition 3 & 4: 一条超边 e ∈ E 是一组自包含的 (key, value) 超节点集合"""
    edge_id: str
    source: str
    nodes: list[HyperNode]

    def to_dict_fact(self) -> dict[str, str]:
        return {n.key: n.value for n in self.nodes}


def flatten_factual_block(obj: dict[str, Any], prefix: str = "") -> list[HyperNode]:
    """
    对应论文 Algorithm 1 (FLATTEN):
    用连接符 ⊕ (" -> ") 将嵌套的 (s, a, s', a', v) 递归展平为无损的 (s ⊕ a ⊕ s' ⊕ a', v) 键值对。
    """
    nodes: list[HyperNode] = []
    for k, v in obj.items():
        if k in ("block_id", "source"):
            continue
        path = f"{prefix} -> {k}" if prefix else k
        if isinstance(v, dict):
            nodes.extend(flatten_factual_block(v, path))
        elif isinstance(v, list):
            nodes.append(HyperNode(key=path, value=", ".join(str(x) for x in v)))
        elif v is not None and str(v).strip() != "":
            nodes.append(HyperNode(key=path, value=str(v)))
    return nodes


class OGRAGHypergraph:
    """论文 Section 4.1.2 & 4.2: 超图 H(I) = (N, E) 及其倒排索引 E(n)"""

    def __init__(self, blocks: list[dict[str, Any]]) -> None:
        self.edges: dict[str, HyperEdge] = {}
        self.nodes: list[HyperNode] = []
        self.node_to_edges: dict[HyperNode, set[str]] = defaultdict(set)

        seen_nodes: set[HyperNode] = set()
        for blk in blocks:
            edge_id = blk["block_id"]
            flat_nodes = flatten_factual_block(blk)
            edge = HyperEdge(edge_id=edge_id, source=blk["source"], nodes=flat_nodes)
            self.edges[edge_id] = edge
            for n in flat_nodes:
                if n not in seen_nodes:
                    seen_nodes.add(n)
                    self.nodes.append(n)
                self.node_to_edges[n].add(edge_id)

        # 构建轻量本地 TF-IDF 向量空间 Z（无外部依赖；实际工程可替换为真实 Embedding 模型）
        self._build_local_vectorizer()

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        text = text.lower()
        # 英文/数字词 + 中文 2-gram 兼顾中英混排汽车术语（如 RNC、A2B、天空声道、头枕）
        en_tokens = re.findall(r"[a-z0-9_+\-\.]+", text)
        zh_chars = re.findall(r"[\u4e00-\u9fff]+", text)
        zh_tokens: list[str] = []
        for seg in zh_chars:
            if len(seg) == 1:
                zh_tokens.append(seg)
            else:
                zh_tokens.extend(seg[i : i + 2] for i in range(len(seg) - 1))
                zh_tokens.extend(seg[i : i + 3] for i in range(len(seg) - 2))
        return en_tokens + zh_tokens

    def _build_local_vectorizer(self) -> None:
        docs = [n.key for n in self.nodes] + [n.value for n in self.nodes]
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(self._tokenize(d)))
        n_docs = max(1, len(docs))
        self.idf = {t: math.log((n_docs + 1) / (c + 1)) + 1.0 for t, c in df.items()}

    def _vec(self, text: str) -> dict[str, float]:
        counts = Counter(self._tokenize(text))
        vec = {t: c * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def similarity(self, text_a: str, text_b: str) -> float:
        va, vb = self._vec(text_a), self._vec(text_b)
        if len(va) > len(vb):
            va, vb = vb, va
        return sum(val * vb.get(tok, 0.0) for tok, val in va.items())

    # =========================================================================
    # 3. Algorithm 2: OG-RETRIEVE(Q, H(I), Z, k, L)
    # =========================================================================
    def og_retrieve(
        self, query: str, k: int = 8, max_hyperedges: int = 5
    ) -> dict[str, Any]:
        # Step 1 (Line 7): N_S(Q) — 按 Key (s ⊕ a) 相似度取 top-k 超节点
        scored_s = sorted(
            ((self.similarity(n.key, query), n) for n in self.nodes),
            key=lambda x: -x[0],
        )
        ns_q = [(round(sc, 4), n) for sc, n in scored_s[:k] if sc > 0.02]

        # Step 2 (Line 8): N_V(Q) — 按 Value (v) 相似度取 top-k 超节点
        scored_v = sorted(
            ((self.similarity(n.value, query), n) for n in self.nodes),
            key=lambda x: -x[0],
        )
        nv_q = [(round(sc, 4), n) for sc, n in scored_v[:k] if sc > 0.02]

        # Step 3 (Line 9): N(Q) = N_S(Q) ∪ N_V(Q)，并记录节点最高相关分用于集合覆盖同分打破平局
        node_score: dict[HyperNode, float] = {}
        for sc, n in ns_q:
            node_score[n] = max(node_score.get(n, 0.0), sc)
        for sc, n in nv_q:
            node_score[n] = max(node_score.get(n, 0.0), sc)
        uncovered: set[HyperNode] = set(node_score.keys())
        relevant_nodes_total = len(uncovered)

        # Step 4 (Line 10-14): 贪心集合覆盖 (Greedy Set-Cover)
        # 严格遵循论文 argmax |{n ∈ N(Q): n ∈ e}|；当覆盖节点数相同时，按节点相关分之和打破平局
        selected_edges: list[dict[str, Any]] = []
        used_edge_ids: set[str] = set()

        while uncovered and len(selected_edges) < max_hyperedges:
            best_edge_id = None
            best_covered: set[HyperNode] = set()
            best_key = (0, 0.0)
            for eid, edge in self.edges.items():
                if eid in used_edge_ids:
                    continue
                cov = uncovered & set(edge.nodes)
                cand_key = (len(cov), sum(node_score[n] for n in cov))
                if cand_key > best_key:
                    best_key = cand_key
                    best_covered = cov
                    best_edge_id = eid

            if not best_edge_id or not best_covered:
                break

            used_edge_ids.add(best_edge_id)
            uncovered -= best_covered
            selected_edges.append(
                {
                    "edge_id": best_edge_id,
                    "source": self.edges[best_edge_id].source,
                    "newly_covered_nodes": len(best_covered),
                    "covered_examples": [f"{n.key} = {n.value}" for n in list(best_covered)[:3]],
                    "fact_dict": self.edges[best_edge_id].to_dict_fact(),
                }
            )

        # 构造论文 Section 4.2.3 原版 Prompt 上下文
        context_lines = [
            f"[{e['edge_id']} | {e['source']}] " + json.dumps(e["fact_dict"], ensure_ascii=False)
            for e in selected_edges
        ]
        paper_prompt = (
            "Given the context below, generate the answer to the given query. "
            "Note that the context is provided as a list of valid facts in a dictionary format.\n\n"
            "Context:\n"
            + "\n".join(context_lines)
            + f"\n\nQuery: {query}\nAnswer:"
        )

        return {
            "query": query,
            "ns_count": len(ns_q),
            "nv_count": len(nv_q),
            "total_relevant_nodes": relevant_nodes_total,
            "ns_top": [(sc, n.key, n.value) for sc, n in ns_q[:4]],
            "nv_top": [(sc, n.key, n.value) for sc, n in nv_q[:4]],
            "selected_hyperedges": selected_edges,
            "paper_prompt": paper_prompt,
        }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    blocks = build_ontology_mapped_factual_blocks()
    hg = OGRAGHypergraph(blocks)

    # 导出完整的 OG-RAG 超图结构供人工/Mentor 审阅
    hypergraph_dump = {
        "stats": {
            "total_hyperedges_E": len(hg.edges),
            "total_unique_hypernodes_N": len(hg.nodes),
        },
        "hyperedges": [
            {
                "edge_id": e.edge_id,
                "source": e.source,
                "fact_dict": e.to_dict_fact(),
            }
            for e in hg.edges.values()
        ],
    }
    (OUT_DIR / "og_rag_hypergraph.json").write_text(
        json.dumps(hypergraph_dump, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    sample_queries = [
        "EV-SUV-X 2027 豪华版能不能适配 ActiveNoiseX RNC 主动路噪消除？前门低音喇叭下潜、A2B 延迟和底盘加速度计分别满足吗？",
        "这款车没有顶棚天空声道，能不能做 3D 沉浸环绕声 SS3D 和主副驾独立头枕声区 SeatZone？应该怎么降级？",
        "EV-SUV-X 的功放独立通道数和 DSP 可用算力 MIPS 是多少？够不够支撑多个算法？",
    ]

    md_lines = [
        "# 严格对齐微软 OG-RAG 论文（arXiv:2412.15235）的音响算法适配演示",
        "",
        f"- **超图规模**：共构建 **{len(hg.edges)} 条超边 ($|E|$)**，展平得到 **{len(hg.nodes)} 个唯一超节点 ($|N|$)**（已导出至 `output/og_rag_hypergraph.json`）。",
        "- **零数据库 & 检索期零 LLM 调用**：严格遵循论文 Algorithm 1 (`FLATTEN`) 与 Algorithm 2 (`OG-RETRIEVE`: $N_S(Q) \\cup N_V(Q)$ + Greedy Set-Cover)。",
        "",
    ]

    for idx, q in enumerate(sample_queries, 1):
        res = hg.og_retrieve(q, k=8, max_hyperedges=5)
        md_lines.extend(
            [
                f"## 示例查询 {idx}：{q}",
                "",
                f"- **双通道召回统计**：按 Key 路径召回 $N_S(Q)$ = `{res['ns_count']}` 个，按 Value 值召回 $N_V(Q)$ = `{res['nv_count']}` 个，合并去重后 $|N(Q)|$ = `{res['total_relevant_nodes']}` 个相关超节点。",
                "- **$N_S(Q)$（Key 属性路径命中 Top 示例）**：",
            ]
        )
        for sc, k_str, v_str in res["ns_top"]:
            md_lines.append(f"  - `(score={sc})` `{k_str}` = `{v_str}`")
        md_lines.append("- **$N_V(Q)$（Value 内容命中 Top 示例）**：")
        for sc, k_str, v_str in res["nv_top"]:
            md_lines.append(f"  - `(score={sc})` `{k_str}` = `{v_str}`")

        md_lines.extend(
            [
                "",
                "- **Greedy Set-Cover 最小精准超边选择过程（$C_H(Q)$）**：",
                "",
                "| 轮次 | 选中超边 ID | 来源表格/文件 | 本轮新覆盖相关节点数 | 命中的关键事实节点示例 |",
                "| :---: | :--- | :--- | :---: | :--- |",
            ]
        )
        for step, e in enumerate(res["selected_hyperedges"], 1):
            ex = " ; ".join(e["covered_examples"][:2])
            md_lines.append(
                f"| Step {step} | `{e['edge_id']}` | `{e['source']}` | **{e['newly_covered_nodes']}** | {ex} |"
            )

        md_lines.extend(
            [
                "",
                "<details>",
                "<summary>点击展开：论文 Section 4.2.3 原版格式 Prompt（可直接发给任意 LLM）</summary>",
                "",
                "```text",
                res["paper_prompt"],
                "```",
                "</details>",
                "",
            ]
        )

    (OUT_DIR / "og_rag_paper_alignment_demo.md").write_text("\n".join(md_lines), encoding="utf-8")

    print(f"OG-RAG 超图构建完成: |E|={len(hg.edges)} 条超边, |N|={len(hg.nodes)} 个超节点")
    for idx, q in enumerate(sample_queries, 1):
        res = hg.og_retrieve(q, k=8, max_hyperedges=5)
        eids = [e["edge_id"] for e in res["selected_hyperedges"]]
        print(f"  Q{idx}: 召回 {res['total_relevant_nodes']} 个相关节点 -> 贪心集合覆盖选出 {len(eids)} 条超边: {eids}")


if __name__ == "__main__":
    main()
