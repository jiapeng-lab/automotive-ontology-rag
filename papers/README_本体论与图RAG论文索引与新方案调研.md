# 本体论 RAG 与图 RAG 论文索引及新方案调研（2024–2026）

本文档用于内部提效项目的 RAG 架构选型与本地论文归档。所有 PDF 均已下载至当前目录，按 **`[机构/模型]_[核心做法]_[英文关键词]_[年份].pdf`** 命名。

---

## 一、微软两篇核心参考论文（已下载）

| 本地文件 | 页数 | 发表 / arXiv | 核心模型与做法 |
| :--- | :---: | :--- | :--- |
| [Microsoft_GraphRAG_知识图谱与分层社区摘要_FromLocalToGlobal_2024.pdf](./Microsoft_GraphRAG_知识图谱与分层社区摘要_FromLocalToGlobal_2024.pdf) | 26 | Microsoft Research, 2024 ([arXiv:2404.16130](https://arxiv.org/abs/2404.16130)) | 无预设 Schema；LLM 抽取实体关系图 + Leiden 层次社区聚类 + 离线预生成社区摘要 + Local / Global Map-Reduce 检索（后续演进出 DRIFT Search 与 LazyGraphRAG） |
| [Microsoft_OG-RAG_本体论驱动超图检索_OntologyGrounded_2024.pdf](./Microsoft_OG-RAG_本体论驱动超图检索_OntologyGrounded_2024.pdf) | 22 | Microsoft Research, EMNLP 2025 ([arXiv:2412.15235](https://arxiv.org/abs/2412.15235)) | 引入领域本体（Ontology）定义概念、属性与关系；将文档映射为**知识超图（Knowledge Hypergraph）**；查询期用集合覆盖优化召回最小精准超边集合，大幅提升事实召回、回答清晰度与可溯源性 |

---

## 二、2025–2026 年代表性新方案（均已下载）

### 1. 本体驱动与逻辑符号增强（强对标“回答清晰、口径统一”）

| 本地文件 | 页数 | 发表 / arXiv | 核心做法与适用场景 |
| :--- | :---: | :--- | :--- |
| [OMD-GraphRAG_本体引导抽取与多维双通道图检索_OntologyGuided_2026.pdf](./OMD-GraphRAG_本体引导抽取与多维双通道图检索_OntologyGuided_2026.pdf) | 10 | 2026.03 ([arXiv:2603.25152](https://arxiv.org/abs/2603.25152)) | 在 GraphRAG 上升级三大模块：**本体引导知识抽取**（消除实体类型漂移）、**多维社区聚类**、**双通道图检索融合**；适合术语体系清晰的多维企业查询 |
| [AntGroup_KAG_领域本体与逻辑符号知识增强_KnowledgeAugmented_2024.pdf](./AntGroup_KAG_领域本体与逻辑符号知识增强_KnowledgeAugmented_2024.pdf) | 33 | 蚂蚁集团, WWW 2025 ([arXiv:2409.13731](https://arxiv.org/abs/2409.13731)) | LLM 友好的语义与知识双向互索引（Mutual Indexing）+ **领域概念本体 + 逻辑形式拆解推理**；适合对严谨性、规则逻辑和低幻觉要求极高的专业/企业问答 |

### 2. 超图与类脑记忆检索（强化多跳推理与多元绑定事实）

| 本地文件 | 页数 | 发表 / arXiv | 核心做法与适用场景 |
| :--- | :---: | :--- | :--- |
| [HyperGraphRAG_多元关系知识超图检索_HypergraphStructured_2025.pdf](./HyperGraphRAG_多元关系知识超图检索_HypergraphStructured_2025.pdf) | 22 | 2025.03 ([arXiv:2503.21322](https://arxiv.org/abs/2503.21322)) | 用**超边（Hyperedge）**直接关联 $n$ 个实体表达多元事实，突破普通知识图谱二元三元组限制；非常适合“车型 + 模块 + 固件版本 + 故障 + 方案”类工程文档 |
| [OSU_HippoRAG2_类脑记忆与个性化PageRank检索_FromRAGToMemory_2025.pdf](./OSU_HippoRAG2_类脑记忆与个性化PageRank检索_FromRAGToMemory_2025.pdf) | 19 | OSU, 2025.02 ([arXiv:2502.14802](https://arxiv.org/abs/2502.14802)) | 在知识图谱中直接保留原始段落节点，结合**个性化 PageRank（PPR）**与在线语义过滤；同时兼顾简单事实检索与跨文档多跳联想 |

### 3. 降本提速与异构图结构（解决离线建库贵、更新慢）

| 本地文件 | 页数 | 发表 / arXiv | 核心做法与适用场景 |
| :--- | :---: | :--- | :--- |
| [HKU_LightRAG_轻量双层局部与全局图检索_SimpleAndFast_2024.pdf](./HKU_LightRAG_轻量双层局部与全局图检索_SimpleAndFast_2024.pdf) | 16 | HKU, 2024.10 ([arXiv:2410.05779](https://arxiv.org/abs/2410.05779)) | 轻量双层检索（Low-level 实体细节 + High-level 主题关系），支持增量插入、实现简单，适合作为企业快速 PoC 基线 |
| [NodeRAG_异构节点图结构优化检索_HeterogeneousNodes_2025.pdf](./NodeRAG_异构节点图结构优化检索_HeterogeneousNodes_2025.pdf) | 26 | 2025.04 ([arXiv:2504.11544](https://arxiv.org/abs/2504.11544)) | 显式设计**异构图（Heterograph）**，区分语义单元、实体、关系、高层发现等不同节点类型，显著压缩建库与存储开销同时提升多跳效果 |
| [LinearRAG_无关系抽取线性三图高效检索_LinearGraph_2025.pdf](./LinearRAG_无关系抽取线性三图高效检索_LinearGraph_2025.pdf) | 20 | ICLR 2026 ([arXiv:2510.10114](https://arxiv.org/abs/2510.10114)) | 绕过昂贵且易幻觉的 LLM 关系抽取，构建**无关系抽取的层级三图结构（Tri-Graph）**，线性复杂度建图 + 局部语义桥接与全局重要性聚合召回 |

> 注：微软的 **LazyGraphRAG** 目前以技术博客与官方代码框架演进形式发布（未单发独立 arXiv 论文），核心思路是用轻量 NLP 建图并将社区摘要推迟到查询期按预算计算。

### 4. 动态时序更新与 Agentic 检索（贴合企业文档持续迭代）

| 本地文件 | 页数 | 发表 / arXiv | 核心做法与适用场景 |
| :--- | :---: | :--- | :--- |
| [Zep_Graphiti_双时态动态知识图谱记忆_TemporalKG_2025.pdf](./Zep_Graphiti_双时态动态知识图谱记忆_TemporalKG_2025.pdf) | 12 | Zep, 2025.01 ([arXiv:2501.13956](https://arxiv.org/abs/2501.13956)) | **双时态知识图谱（Bi-temporal KG）**，同时记录“事实生效时间”和“入库时间”，支持实时增量更新与旧版本失效管理，避免内部 SOP/规范新旧打架 |
| [Graph-R1_端到端强化学习Agentic图检索_AgenticGraphRAG_2025.pdf](./Graph-R1_端到端强化学习Agentic图检索_AgenticGraphRAG_2025.pdf) | 21 | 2025.07 ([arXiv:2507.21892](https://arxiv.org/abs/2507.21892)) | 端到端强化学习驱动的 **Agentic GraphRAG**，让 Agent 多轮自主规划、调用图谱检索工具并核验证据链，解决单轮固定流水线在复杂问题上的不足 |

---

## 三、对内部提效项目的组合参考

如果目标是 **“回答结构清晰 + 事实准确可溯源 + 便于持续同步更新”**：
1. **核心底座（清晰度）**：借鉴 **OG-RAG + OMD-GraphRAG / HyperGraphRAG** —— 定义贴合Tier-1业务的轻量本体 Schema 与多元事实超边，约束入库口径和回答结构。
2. **版本同步（可维护性）**：借鉴 **Zep / Graphiti 双时态思路** —— 为知识条目维护生效时间与版本状态，增量更新时自动让旧条目失效。
3. **检索引擎（性价比与准确度）**：借鉴 **HippoRAG 2 / NodeRAG / Agentic 路由** —— 保留原文段落锚点用于溯源，按问题复杂度动态切换精准本体过滤与多跳图检索。
