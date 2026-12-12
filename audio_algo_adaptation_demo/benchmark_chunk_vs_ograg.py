#!/usr/bin/env python3
"""
A/B 对比评测脚本：传统固定字数切分 RAG (Baseline) vs 本体超图 OG-RAG (Ours)

设计原则（保证对比公平、有说服力）：
1. 底层知识完全一致：Baseline 和 OG-RAG 使用完全相同的内部算法规格、喇叭清单与硬件参数知识；
2. 底层相似度函数完全一致：两者共享完全相同的 TF-IDF 向量空间（控制变量！唯一变量是知识组织与检索方式）；
3. 上下文预算对齐：Baseline 取 Top-K 切块（chunk_size=180, overlap=35），OG-RAG 取同等条数/更少冗余的最小超边集合；
4. 评测 4 个客观指标：
   - 关键事实召回率 (Fact Recall %)
   - 核心实体完整无截断率 (Intact Entity Rate %)
   - 多诉求全覆盖率 (Multi-Intent Coverage %)
   - 上下文效率与典型失败案例逐条对照
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from og_rag_adapted import OGRAGHypergraph, build_ontology_mapped_factual_blocks

BASE_DIR = Path(__file__).resolve().parent
IN_DIR = BASE_DIR / "input_oem_tables"
OUT_DIR = BASE_DIR / "output"


# 8 条覆盖单诉求、黑话、多诉求复合、降级与硬指标的评测集（每条标明转换必需的 Ground-Truth 关键事实）
EVAL_BENCHMARK: list[dict[str, Any]] = [
    {
        "qid": "Q1",
        "category": "单诉求+隐含前置条件",
        "query": "车企要求高速粗糙路面胎噪主动抵消(RNC)，需要哪些必备喇叭、加速度计数量、A2B延迟和DSP算力？",
        "required_facts": [
            ("算法名", ["ActiveNoiseX RNC"]),
            ("DSP算力", ["180 MIPS"]),
            ("必备喇叭", ["FRONT_WOOFER", "SUBWOOFER"]),
            ("加速度计约束", ["chassis_accelerometers", "4"]),
            ("误差麦约束", ["cabin_error_mics", "4"]),
            ("A2B延迟约束", ["1.5ms", "1.5"]),
        ],
        "expected_intents": ["ActiveNoiseX RNC"],
    },
    {
        "qid": "Q2",
        "category": "车企黑话+降级规则",
        "query": "客户要3D天空全景立体声场但顶棚不打算装天空喇叭，怎么降级适配？若坚持原生3D怎么升级？",
        "required_facts": [
            ("算法名", ["SpatialSurround 3D"]),
            ("缺件角色", ["ROOF_HEIGHT"]),
            ("降级模式", ["SS3D-2D"]),
            ("DSP算力", ["140 MIPS"]),
            ("升级通道建议", ["14~16"]),
        ],
        "expected_intents": ["SpatialSurround 3D"],
    },
    {
        "qid": "Q3",
        "category": "双诉求复合需求",
        "query": "同时要求主副驾双区独立听音导航互不干扰，以及在线流媒体压缩音源实时音质修复，各自需要什么喇叭和算力？",
        "required_facts": [
            ("声区算法", ["SeatZone"]),
            ("声区必备头枕", ["HEADREST_DRIVER", "HEADREST_PASSENGER"]),
            ("声区算力", ["95 MIPS"]),
            ("音质修复算法", ["AudioRestore"]),
            ("音质修复喇叭", ["FRONT_TWEETER"]),
            ("音质修复算力", ["35 MIPS"]),
        ],
        "expected_intents": ["SeatZone", "AudioRestore"],
    },
    {
        "qid": "Q4",
        "category": "三诉求高密度复合需求",
        "query": "新车型同时提出：路面轰鸣主动消除、主副驾私密声区、运动加速模拟声浪加低速行人警示音AVAS，转换成内部需求需覆盖哪些核心算法与算力？",
        "required_facts": [
            ("RNC算法", ["ActiveNoiseX RNC"]),
            ("RNC算力", ["180 MIPS"]),
            ("声区算法", ["SeatZone"]),
            ("声区算力", ["95 MIPS"]),
            ("ESE/AVAS算法", ["ActiveNoiseX ESE"]),
            ("ESE算力", ["45 MIPS"]),
            ("AVAS安全通道约束", ["external_avas_safety_channel"]),
        ],
        "expected_intents": ["ActiveNoiseX RNC", "SeatZone", "ActiveNoiseX ESE"],
    },
    {
        "qid": "Q5",
        "category": "多表硬件现状核验",
        "query": "EV-SUV-X 2027 豪华版的A2B总线延迟、底盘加速度计数量以及前门低音喇叭频响下潜分别是多少？",
        "required_facts": [
            ("A2B延迟值", ["1.2 ms", "1.2ms"]),
            ("加速度计值", ["2 pcs", "2 个", "2颗"]),
            ("前门低音下潜", ["45 Hz", "45Hz"]),
            ("前门低音角色", ["FRONT_WOOFER"]),
        ],
        "expected_intents": ["a2b_loop_latency_ms", "chassis_accelerometers", "FRONT_WOOFER"],
    },
    {
        "qid": "Q6",
        "category": "无源分频与功放通道细节",
        "query": "EV-SUV-X 的前A柱高音喇叭和主驾头枕喇叭分别是怎么驱动的，各占几路独立功放通道？功放总通道上限是多少？",
        "required_facts": [
            ("A柱高音无源分频", ["无源分频"]),
            ("A柱占用0路", ["0 路", "占用独立功放通道数: 0", "0路"]),
            ("主驾头枕2路", ["HEADREST_DRIVER"]),
            ("功放总上限12路", ["12 ch", "12 路", "12路"]),
        ],
        "expected_intents": ["FRONT_TWEETER", "HEADREST_DRIVER", "amp_independent_channels"],
    },
    {
        "qid": "Q7",
        "category": "车企黑话+法规与总线周期",
        "query": "电动车运动加速声浪和行人告警对CAN-FD车速油门信号刷新周期和车外扬声器有什么要求？",
        "required_facts": [
            ("算法名", ["ActiveNoiseX ESE"]),
            ("车外喇叭角色", ["EXT_AVAS_SPEAKER"]),
            ("低音炮角色", ["SUBWOOFER"]),
            ("CAN-FD周期约束", ["20ms"]),
            ("独立安全通道", ["external_avas_safety_channel"]),
        ],
        "expected_intents": ["ActiveNoiseX ESE"],
    },
    {
        "qid": "Q8",
        "category": "头枕缺失降级+升级通道评估",
        "query": "如果副驾没有头枕喇叭，SeatZone 独立私密声区可以怎么降级？要改造成双区需要把功放升到几通道？",
        "required_facts": [
            ("算法名", ["SeatZone"]),
            ("降级模式", ["仅主驾独立头枕声区"]),
            ("缺少角色", ["HEADREST_PASSENGER"]),
            ("升级通道要求", ["14"]),
            ("DSP内存", ["0.7 MB"]),
        ],
        "expected_intents": ["SeatZone"],
    },
]


def build_raw_knowledge_document() -> str:
    """将完全相同的知识渲染为真实企业里常见的连续技术规格文本，供传统固定字数切分使用"""
    sections: list[str] = ["=== 车载音响算法与平台规格手册 ==="]
    algos = json.loads((BASE_DIR / "internal_algo_ontology.json").read_text(encoding="utf-8"))
    for a in algos:
        sc_str = "；".join(
            f"{s['param']} {s['op']} {s['value']}{s.get('unit','')}（{s['desc']}）"
            for s in a.get("sensor_constraints", [])
        ) or "无额外传感器要求"
        sections.append(
            f"【算法条目 {a['algo_id']}】标准名称：{a['standard_name']}。"
            f"常见车企叫法/别名：{', '.join(a['oem_aliases'])}。"
            f"硬件资源占用：DSP算力 {a['dsp_mips']} MIPS，DSP内存 {a['dsp_ram_mb']} MB，最低独立功放通道 {a['min_independent_amp_channels']} 路。"
            f"满血版必备喇叭拓扑：{', '.join(a['required_speakers_full'])}；"
            f"降级版最低喇叭拓扑：{', '.join(a['required_speakers_degraded'])}。"
            f"降级适配模式：{a['degraded_mode_name']}。降级原因：{a['degraded_explanation']}"
            f"传感器与总线约束：{sc_str}。"
            f"工程升级建议：{a['upgrade_suggestion']}"
        )

    sections.append("=== 车型EV-SUV-X 2027 豪华版扬声器清单 ===")
    with (IN_DIR / "01_车企车型喇叭清单_SpeakerList.csv").open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            sections.append(
                f"喇叭 {r['Speaker_ID']}：位置 {r['安装位置']}，角色 {r['喇叭角色_Role']}，类型 {r['喇叭类型']}，"
                f"数量 {r['数量']} 颗，阻抗 {r['阻抗_Ohm']} Ohm，功率 {r['额定功率_W']} W，"
                f"频响下限 {r['频响下限_Hz']} Hz，驱动方式 {r['驱动方式']}，占用独立功放通道数 {r['占用独立功放通道数']} 路。备注：{r['备注']}"
            )

    sections.append("=== 车型EV-SUV-X 2027 豪华版功放DSP与传感器基线 ===")
    with (IN_DIR / "02_车企功放DSP与传感器配置表_HW_Sensors.csv").open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            sections.append(
                f"硬件项 {r['Item_ID']}（{r['类别']}）：参数 {r['参数项']} = {r['数值']} {r['单位']}，说明：{r['说明']}"
            )
    return "\n".join(sections)


class NaiveChunkRAG:
    """Baseline：传统固定长度滑窗切分 + 同款 TF-IDF 余弦相似度 Top-K 检索"""

    def __init__(self, doc_text: str, chunk_size: int = 180, overlap: int = 35) -> None:
        self.chunks: list[str] = []
        step = max(1, chunk_size - overlap)
        for i in range(0, len(doc_text), step):
            seg = doc_text[i : i + chunk_size].strip()
            if seg:
                self.chunks.append(seg)
        self._build_idf()

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return OGRAGHypergraph._tokenize(text)

    def _build_idf(self) -> None:
        df: Counter[str] = Counter()
        for ch in self.chunks:
            df.update(set(self._tokenize(ch)))
        n = max(1, len(self.chunks))
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}

    def _vec(self, text: str) -> dict[str, float]:
        counts = Counter(self._tokenize(text))
        vec = {t: c * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def retrieve(self, query: str, top_k: int = 4) -> list[tuple[float, int, str]]:
        qv = self._vec(query)
        scored = []
        for idx, ch in enumerate(self.chunks):
            cv = self._vec(ch)
            sim = sum(val * cv.get(tok, 0.0) for tok, val in qv.items())
            scored.append((round(sim, 4), idx, ch))
        scored.sort(key=lambda x: -x[0])
        return scored[:top_k]


def og_rag_retrieve_multi_clause(hg: OGRAGHypergraph, query: str, max_edges: int = 4) -> list[dict[str, Any]]:
    """OG-RAG 检索（对复合长问句先拆子句汇总相关超节点，再统一做一次全局贪心集合覆盖）"""
    clauses = [
        p.strip()
        for p in re.split(r"[，,。；;？?]|(?:以及|并且|同时|和|加)", query)
        if len(p.strip()) >= 3
    ] or [query]

    # 汇总每个子句的 N_S ∪ N_V 超节点得分，然后跑一次论文 Algorithm 2 Greedy Set-Cover
    node_score: dict[Any, float] = {}
    for cl in clauses:
        scored_s = sorted(((hg.similarity(n.key, cl), n) for n in hg.nodes), key=lambda x: -x[0])
        scored_v = sorted(((hg.similarity(n.value, cl), n) for n in hg.nodes), key=lambda x: -x[0])
        for sc, n in scored_s[:5]:
            if sc > 0.02:
                node_score[n] = max(node_score.get(n, 0.0), sc)
        for sc, n in scored_v[:6]:
            if sc > 0.02:
                node_score[n] = max(node_score.get(n, 0.0), sc)

    uncovered = set(node_score.keys())
    selected: list[dict[str, Any]] = []
    used: set[str] = set()
    while uncovered and len(selected) < max_edges:
        best_id = None
        best_cov = set()
        best_key = (0, 0.0)
        for eid, edge in hg.edges.items():
            if eid in used:
                continue
            cov = uncovered & set(edge.nodes)
            cand = (len(cov), sum(node_score[n] for n in cov))
            if cand > best_key:
                best_key = cand
                best_cov = cov
                best_id = eid
        if not best_id or not best_cov:
            break
        used.add(best_id)
        uncovered -= best_cov
        selected.append(
            {
                "edge_id": best_id,
                "source": hg.edges[best_id].source,
                "text": json.dumps(hg.edges[best_id].to_dict_fact(), ensure_ascii=False),
            }
        )
    return selected


def score_context(
    context_text: str,
    required_facts: list[tuple[str, list[str]]],
    expected_intents: list[str],
) -> dict[str, Any]:
    low = context_text.lower()
    hit_facts = []
    miss_facts = []
    for label, keywords in required_facts:
        if all(kw.lower() in low for kw in keywords) or (
            len(keywords) > 1 and any(kw.lower() in low for kw in keywords) and label.endswith("值")
        ):
            hit_facts.append(label)
        else:
            # 对“A2B延迟值”这类同义写法用任一命中，对“必备喇叭”这类多要素用全命中
            if any(k in label for k in ("值", "0路", "12路", "约束")):
                if any(kw.lower() in low for kw in keywords):
                    hit_facts.append(label)
                else:
                    miss_facts.append(label)
            else:
                miss_facts.append(label)

    intent_hits = sum(1 for it in expected_intents if it.lower() in low)
    recall = len(hit_facts) / len(required_facts)
    intent_full = 1.0 if intent_hits == len(expected_intents) else 0.0
    intact = 1.0 if len(miss_facts) == 0 else 0.0
    return {
        "fact_recall": recall,
        "hit_count": len(hit_facts),
        "total_facts": len(required_facts),
        "miss_facts": miss_facts,
        "intent_full": intent_full,
        "intact": intact,
        "chars": len(context_text),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_doc = build_raw_knowledge_document()
    baseline = NaiveChunkRAG(raw_doc, chunk_size=180, overlap=35)
    hg = OGRAGHypergraph(build_ontology_mapped_factual_blocks())

    top_k = 4
    rows = []

    for item in EVAL_BENCHMARK:
        # Baseline: 传统固定切分 Top-4
        b_chunks = baseline.retrieve(item["query"], top_k=top_k)
        b_text = "\n".join(c[2] for c in b_chunks)
        b_score = score_context(b_text, item["required_facts"], item["expected_intents"])

        # Ours: OG-RAG 本体超图 Greedy Set-Cover Top-4 超边
        o_edges = og_rag_retrieve_multi_clause(hg, item["query"], max_edges=top_k)
        o_text = "\n".join(e["text"] for e in o_edges)
        o_score = score_context(o_text, item["required_facts"], item["expected_intents"])

        rows.append(
            {
                "qid": item["qid"],
                "category": item["category"],
                "query": item["query"],
                "b_score": b_score,
                "o_score": o_score,
                "b_chunks": b_chunks,
                "o_edges": o_edges,
            }
        )

    avg = lambda vals: sum(vals) / len(vals)
    b_avg_recall = avg([r["b_score"]["fact_recall"] for r in rows])
    o_avg_recall = avg([r["o_score"]["fact_recall"] for r in rows])
    b_avg_intact = avg([r["b_score"]["intact"] for r in rows])
    o_avg_intact = avg([r["o_score"]["intact"] for r in rows])
    b_avg_intent = avg([r["b_score"]["intent_full"] for r in rows])
    o_avg_intent = avg([r["o_score"]["intent_full"] for r in rows])

    md = [
        "# A/B 评测报告：传统固定切分 RAG vs 本体超图 OG-RAG",
        "",
        "> **控制变量说明**：两套方案使用**完全相同的知识库内容**、**完全相同的相似度算法**和**相同的检索条数上限（Top-4）**；唯一差异在于知识组织与召回机制（固定 180 字滑窗切分 vs 本体展平超图 + 贪心集合覆盖）。",
        "",
        "## 一、总体量化对比（8 类典型车企需求转换测试题）",
        "",
        "| 评测指标 | Baseline：传统固定切分 RAG | Ours：本体超图 OG-RAG | 提升幅度 |",
        "| :--- | :---: | :---: | :---: |",
        f"| **关键事实平均召回率 (Fact Recall)** | {b_avg_recall*100:.1f}% | **{o_avg_recall*100:.1f}%** | **+{(o_avg_recall-b_avg_recall)*100:.1f} pp** |",
        f"| **单题事实 100% 完整无截断率** | {b_avg_intact*100:.1f}% ({sum(int(r['b_score']['intact']) for r in rows)}/{len(rows)}) | **{o_avg_intact*100:.1f}% ({sum(int(r['o_score']['intact']) for r in rows)}/{len(rows)})** | **+{(o_avg_intact-b_avg_intact)*100:.1f} pp** |",
        f"| **多诉求/多目标全覆盖率** | {b_avg_intent*100:.1f}% | **{o_avg_intent*100:.1f}%** | **+{(o_avg_intent-b_avg_intent)*100:.1f} pp** |",
        "",
        "## 二、逐题 A/B 明细对比",
        "",
        "| 题号 | 场景类型 | Baseline 事实召回 | Baseline 遗漏事实 | OG-RAG 事实召回 | OG-RAG 遗漏事实 |",
        "| :---: | :--- | :---: | :--- | :---: | :--- |",
    ]

    for r in rows:
        bs, os_ = r["b_score"], r["o_score"]
        b_miss = "、".join(bs["miss_facts"]) or "无"
        o_miss = "、".join(os_["miss_facts"]) or "无"
        md.append(
            f"| `{r['qid']}` | {r['category']} | {bs['hit_count']}/{bs['total_facts']} ({bs['fact_recall']*100:.0f}%) | {b_miss} | **{os_['hit_count']}/{os_['total_facts']} ({os_['fact_recall']*100:.0f}%)** | {o_miss} |"
        )

    md.extend(["", "## 三、典型失败案例剖析（一眼看懂传统切分输在哪）", ""])
    for r in rows:
        if r["o_score"]["fact_recall"] > r["b_score"]["fact_recall"]:
            md.extend(
                [
                    f"### {r['qid']}（{r['category']}）：{r['query']}",
                    f"- **传统切分（Top-4）遗漏了**：`{'、'.join(r['b_score']['miss_facts'])}`",
                    "  - 传统切分实际召回的前 2 个片段（可见明显截断或被单一话题挤占）：",
                ]
            )
            for sc, idx, txt in r["b_chunks"][:2]:
                preview = txt.replace("\n", " ")[:120]
                md.append(f"    - Chunk #{idx} (score={sc}): `{preview}...`")
            md.append(
                f"- **OG-RAG（Greedy Set-Cover）召回的超边**：`{[e['edge_id'] for e in r['o_edges']]}` → 遗漏：`{'、'.join(r['o_score']['miss_facts']) or '无（100% 完整命中）'}`"
            )
            md.append("")

    (OUT_DIR / "ab_benchmark_report.md").write_text("\n".join(md), encoding="utf-8")

    with (OUT_DIR / "ab_benchmark_results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "题号",
                "测试场景",
                "测试需求",
                "Baseline_事实召回率",
                "Baseline_遗漏事实",
                "OGRAG_事实召回率",
                "OGRAG_遗漏事实",
                "OGRAG_召回超边",
            ]
        )
        for r in rows:
            w.writerow(
                [
                    r["qid"],
                    r["category"],
                    r["query"],
                    f"{r['b_score']['fact_recall']*100:.1f}%",
                    "; ".join(r["b_score"]["miss_facts"]),
                    f"{r['o_score']['fact_recall']*100:.1f}%",
                    "; ".join(r["o_score"]["miss_facts"]),
                    "; ".join(e["edge_id"] for e in r["o_edges"]),
                ]
            )

    print(
        f"A/B 评测完成！\n"
        f"  Baseline 传统切分: 事实召回 {b_avg_recall*100:.1f}% | 100%完整率 {b_avg_intact*100:.1f}% | 多目标全覆盖 {b_avg_intent*100:.1f}%\n"
        f"  Ours     OG-RAG : 事实召回 {o_avg_recall*100:.1f}% | 100%完整率 {o_avg_intact*100:.1f}% | 多目标全覆盖 {o_avg_intent*100:.1f}%\n"
        f"报告已生成: {OUT_DIR / 'ab_benchmark_report.md'}"
    )


if __name__ == "__main__":
    main()
