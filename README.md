# Automotive Ontology-RAG & Audio Algorithm Adaptation (零数据库本体建模与需求转换原型)

面向汽车声学与座舱需求工程的**零数据库本体建模（Entity Modeling）+ 本体超图检索（OG-RAG）**提效项目，核心解决：**外部车企需求（SOR/RFQ）→ 内部标准工程需求转换**与**音响算法适配度评估**。

> **合规与安全声明**：本仓库所有样例数据均基于公开汽车行业标准（ISO 16750、LV 124、ISO 26262、AUTOSAR、Google Android 14 AAOS CDD、COVESA VSS）及公开产品资料合成，**不包含任何车企保密文档、公司内部机密数据或真实 API Key**。本地放入的真实业务数据请统一置于 `private_data/`（已在 `.gitignore` 中永久忽略）。

---

## 一、仓库目录结构

```text
.
├── app.py                           # ⭐ 一键启动本地可视化 Web 工作台（零依赖，拖拽上传 + 多结构模板导出）
├── 启动工具.command / 启动工具.bat   # ⭐ macOS / Windows 双击直接打开浏览器工作台
├── test_files/                      # ⭐ 全部 8 种格式的测试样例文件（.xlsx/.docx/.csv/.reqif/.md/.txt/.json/.pdf）
├── templates/                       # ⭐ 预制 5 套不同结构的需求输出模板文档（SYS.2 / Compliance / OpenPoints / 多Sheet分工 / ReqIF）
├── audio_algo_adaptation_demo/      # 核心：音响算法适配度评估 + 多格式新需求转换器（OG-RAG + 可选 LLM）
│   ├── input_oem_tables/            #   模拟车企 3 张输入表（喇叭清单 / 硬件传感 / 算法需求）
│   ├── sample_multi_format_inputs/  #   4 种车企多格式样例（.xlsx 多Sheet合并单元格 / .docx / .reqif / .md）
│   ├── input_loader.py              #   零依赖多格式解析器（.xlsx/.docx/.csv/.reqif/.md/.txt/.json/.pdf/目录批量）
│   ├── extraction_pipeline.py       #   可观察 3 步抽取引擎（As-Is/To-Be 分离 + 原文证据质检 + 单位自动换算）
│   ├── export_templates.py          #   5 套预制结构文档导出引擎（真 .xlsx / 真 .docx / .reqif / .csv / .md / .json）
│   ├── incomplete_oem_scenarios.json#   6 套预制「对方残缺需求」演示场景（前端默认可选）
│   ├── internal_algo_ontology.json  #   内部音响算法本体知识（支持网页在线修改并热重载超图）
│   ├── og_rag_adapted.py            #   严格对齐微软 OG-RAG 论文 Algorithm 1 & 2 的超图实现
│   ├── convert_requirement.py       #   输入任意文件/目录/文本 -> 内部标准需求 + 缺失项精确映射（离线/DeepSeek/vLLM）
│   ├── run_adaptation_check.py      #   三表联动适配度 + DSP 总算力与功放通道系统级核算
│   ├── benchmark_chunk_vs_ograg.py  #   8 题快速 A/B 对比脚本
│   ├── llm_client.py                #   零依赖 OpenAI 兼容客户端（适配 DeepSeek / 内网 Qwen / Ollama）
│   ├── .env.example                 #   API 配置模板（复制为 .env 使用，绝不入库）
│   └── output/                      #   生成的评审报告与 Excel 合规矩阵
├── benchmark_dataset_eval/          # 30 题 5 分层评测数据集 + 三组对照实验（Chunk-180 / Chunk-400 / OG-RAG）
│   ├── knowledge_base/              #   10 个车载音响算法 + 3 档车型硬件平台基线
│   ├── dataset/                     #   30 条分级评测集（JSON + Excel CSV）
│   ├── build_dataset.py             #   数据集与等价规格手册构建脚本
│   ├── run_full_benchmark.py        #   三组对照评测 + DeepSeek 端到端回答对比
│   └── output/                      #   30 题量化对比报告 + DeepSeek 端到端质量对照
├── entity_model_mvp/                # 通用车规需求映射 V0.1 实体模型骨架（含版本隔离与规则核验）
├── papers/                          # 11 篇本体论/图 RAG 论文调研索引（PDF 可用 scripts/download_papers.py 一键下载）
├── real_requirements_refs/          # 公开行业真实需求与本体参考（Android 14 AAOS 130 条需求、COVESA VSS）
└── scripts/                         # 仓库维护工具（密钥泄漏扫描、论文一键下载、8格式测试文件生成）
```

---

## 二、核心实验对比（30 题 5 分层数据集，同等上下文预算）

详见 [benchmark_dataset_eval/output/benchmark_30_report.md](./benchmark_dataset_eval/output/benchmark_30_report.md) 与 [end2end_deepseek_comparison.md](./benchmark_dataset_eval/output/end2end_deepseek_comparison.md)：

| 评测指标 | Baseline-1<br>(180字切分 / Top-5) | Baseline-2<br>(400字切分 / Top-5) | Ours：OG-RAG 本体超图<br>(加权集合覆盖 / Top-3) | 相比最佳切分提升 |
| :--- | :---: | :---: | :---: | :---: |
| **关键事实平均召回率** | 53.7% | 82.8% | **96.2%** | **+13.4 pp** |
| **单题事实 100% 完整无截断率** | 13.3% (4/30) | 40.0% (12/30) | **90.0% (27/30)** | **+50.0 pp（2.25 倍）** |
| **平均召回上下文字符数** | 892 字 | 1,978 字 | **1,954 字** | 同等 Token 预算 |

---

## 三、快速运行（纯 Python 3 标准库，零外部依赖）

### 方式 A：图形化 Web 工作台（最易用，按「建超图 → 生产需求」两大步组织）
```bash
# 命令行一键启动（自动打开浏览器 http://127.0.0.1:8765）：
python3 app.py
```
- 或直接在文件夹里双击 **`启动工具.command`**（macOS）/ **`启动工具.bat`**（Windows）。
- **两大核心步骤 + 完整溯源能力**：
  1. **第一步：内部资料 → 建立超图（OG-PREPROCESS）**：拖拽上传内部规格文档增量入图、可视化查看 SVG 超图拓扑、在线修改算法本体并零重启热重载；
  2. **第二步：通过超图 → 生产内部需求（OG-RETRIEVE）**：内置 6 套「对方残缺需求」模拟场景默认可选、支持拖入 8 种格式外部文件、原文蓝绿证据高亮、4 步流程可视进度条、每条内部需求与缺失项均可一键弹窗回溯「📄 外部原文」与「📘 内部本体依据」，并按 5 套预制结构模板一键导出真 `.xlsx` / `.docx` / `.reqif`；
  3. **企业内网使用**：真实脱敏数据统一放本地 `private_data/`（已被 `.gitignore` 永久忽略），模型配置在 `.env` 中切换为内网 `vLLM (Qwen/DeepSeek)` 或本地 `Ollama` 即可零改代码运行。

### 方式 B：命令行批量运行
```bash
# 1. 运行 30 题三组对照评测（离线即跑，无需 API）
cd benchmark_dataset_eval
python3 build_dataset.py
python3 run_full_benchmark.py

# 2. 输入任意多格式车企需求文件或整个目录 -> 转换为内部标准工程需求（支持 .xlsx/.docx/.csv/.reqif/.md/.txt/.json/.pdf）
cd ../audio_algo_adaptation_demo
python3 convert_requirement.py --input sample_multi_format_inputs --offline --out-prefix multi_format_converted
#    或直接输入一句新需求（配置 .env 自动启用 DeepSeek / 内网自部署模型）：
python3 convert_requirement.py "希望高速粗糙路面胎噪明显降低，且主副驾听导航和看视频互不打扰"

# 3. 如需接入 DeepSeek 或公司内网自部署 Qwen/DeepSeek (vLLM / Ollama)
cp .env.example .env
# 编辑 .env 填入 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL 后重新运行即可

# 4. 可选：一键下载 11 篇参考论文 PDF 到本地 papers/
cd ..
python3 scripts/download_papers.py
```

---

## 四、核心参考论文、链接与代码映射

> 详细对比笔记见 [papers/README_本体论与图RAG论文索引与新方案调研.md](./papers/README_本体论与图RAG论文索引与新方案调研.md)；运行 `python3 scripts/download_papers.py` 可一键将以下 11 篇论文 PDF 下载到本地 `papers/` 目录。

### 1. 本项目直接对齐的核心论文（4 篇）

| 论文 / 框架 | 机构与发表 | 原文与 PDF 链接 | 本项目借鉴的做法与对应代码 |
| :--- | :--- | :--- | :--- |
| **OG-RAG**: *Ontology-Grounded Retrieval-Augmented Generation for Large Language Models* | Microsoft Research, EMNLP 2025 | [arXiv:2412.15235](https://arxiv.org/abs/2412.15235) · [PDF](https://arxiv.org/pdf/2412.15235.pdf) | **核心主干**：领域本体 + `FLATTEN` 展平超图（Alg.1）+ 双通道召回 $N_S \cup N_V$ 与贪心集合覆盖（Alg.2），零数据库。见 [og_rag_adapted.py](./audio_algo_adaptation_demo/og_rag_adapted.py)、[run_full_benchmark.py](./benchmark_dataset_eval/run_full_benchmark.py) |
| **GraphRAG**: *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* | Microsoft Research, 2024 | [arXiv:2404.16130](https://arxiv.org/abs/2404.16130) · [PDF](https://arxiv.org/pdf/2404.16130.pdf) | 图结构索引与 Local/Global 分层 sensemaking 基础思想（含后续微软官方演进 **LazyGraphRAG** 与 **DRIFT Search**） |
| **KAG**: *Boosting LLMs in Professional Domains via Knowledge Augmented Generation* | 蚂蚁集团, WWW 2025 | [arXiv:2409.13731](https://arxiv.org/abs/2409.13731) · [PDF](https://arxiv.org/pdf/2409.13731.pdf) | 领域概念本体 + **确定性符号/规则计算层**（算硬指标 Gap、DSP 总算力与功放通道总账，不靠 LLM 猜数字）。见 [run_adaptation_check.py](./audio_algo_adaptation_demo/run_adaptation_check.py)、[run_mapper.py](./entity_model_mvp/run_mapper.py) |
| **OMD-GraphRAG**: *Enhancing GraphRAG with Ontology-Guided Extraction, Multi-Dimensional Clustering and Dual-Channel Fusion* | 2026.03 | [arXiv:2603.25152](https://arxiv.org/abs/2603.25152) · [PDF](https://arxiv.org/pdf/2603.25152.pdf) | **本体引导抽取**（入口强 Schema 约束，消除实体类型漂移）。见 [convert_requirement.py](./audio_algo_adaptation_demo/convert_requirement.py) |

### 2. 其他延伸参考前沿论文（2024–2026，7 篇）

| 论文 / 框架 | 关键方向 | 原文与 PDF 链接 | 核心亮点 |
| :--- | :--- | :--- | :--- |
| **HyperGraphRAG** | 多元关系超图 | [arXiv:2503.21322](https://arxiv.org/abs/2503.21322) · [PDF](https://arxiv.org/pdf/2503.21322.pdf) | 用超边直接表达 $n$ 元绑定事实（突破二元三元组限制），适合“车型+喇叭+参数+工况”工程文档 |
| **HippoRAG 2** (*From RAG to Memory*) | 类脑记忆与 PPR | [arXiv:2502.14802](https://arxiv.org/abs/2502.14802) · [PDF](https://arxiv.org/pdf/2502.14802.pdf) | 保留原文段落节点 + 个性化 PageRank，兼顾简单事实查找与跨文档多跳联想 |
| **Zep / Graphiti** | 双时态动态更新 | [arXiv:2501.13956](https://arxiv.org/abs/2501.13956) · [PDF](https://arxiv.org/pdf/2501.13956.pdf) | 双时态知识图谱（生效时间 + 入库时间），支持旧规格失效隔离（借鉴于 [internal_product_specs.json](./entity_model_mvp/data/internal_product_specs.json) 的 `active/deprecated` 字段） |
| **LightRAG** | 轻量双层图检索 | [arXiv:2410.05779](https://arxiv.org/abs/2410.05779) · [PDF](https://arxiv.org/pdf/2410.05779.pdf) | 轻量 Local/Global 双层检索与增量更新，工程基线友好 |
| **NodeRAG** | 异构节点图优化 | [arXiv:2504.11544](https://arxiv.org/abs/2504.11544) · [PDF](https://arxiv.org/pdf/2504.11544.pdf) | 显式区分异构节点类型，降低建库存储开销同时提升多跳推理 |
| **LinearRAG** | 低成本线性三图 | [arXiv:2510.10114](https://arxiv.org/abs/2510.10114) · [PDF](https://arxiv.org/pdf/2510.10114.pdf) | ICLR 2026，绕过昂贵关系抽取的线性复杂度 Tri-Graph 架构 |
| **Graph-R1** | Agentic 图检索 | [arXiv:2507.21892](https://arxiv.org/abs/2507.21892) · [PDF](https://arxiv.org/pdf/2507.21892.pdf) | 端到端强化学习驱动的多轮 Agentic GraphRAG 证据核验 |

---

## 五、防密钥泄漏规范

- 所有密钥只放本地 `.env` 或系统环境变量，严禁写入代码或提交到 Git；
- 仓库已内置提交前检查脚本 [scripts/check_secrets.py](./scripts/check_secrets.py)（并在本地挂入 `.git/hooks/pre-commit`），每次 `git commit` 自动拦截疑似 API Key、Token 或 `.env` 文件。
