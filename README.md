# Automotive Ontology-RAG & Audio Algorithm Adaptation (零数据库本体建模与需求转换原型)

面向汽车声学与座舱需求工程的**零数据库本体建模（Entity Modeling）+ 本体超图检索（OG-RAG）**提效项目，核心解决：**外部车企需求（SOR/RFQ）→ 内部标准工程需求转换**与**音响算法适配度评估**。

> **合规与安全声明**：本仓库所有样例数据均基于公开汽车行业标准（ISO 16750、LV 124、ISO 26262、AUTOSAR、Google Android 14 AAOS CDD、COVESA VSS）及公开产品资料合成，**不包含任何车企保密文档、公司内部机密数据或真实 API Key**。本地放入的真实业务数据请统一置于 `private_data/`（已在 `.gitignore` 中永久忽略）。

---

## 一、仓库目录结构

```text
.
├── audio_algo_adaptation_demo/      # 核心：音响算法适配度评估 + 新需求转换器（OG-RAG + 可选 LLM）
│   ├── input_oem_tables/            #   模拟车企 3 张输入表（喇叭清单 / 硬件传感 / 算法需求）
│   ├── internal_algo_ontology.json  #   内部音响算法本体知识（标准名/别名/满血与降级拓扑/算力）
│   ├── og_rag_adapted.py            #   严格对齐微软 OG-RAG 论文 Algorithm 1 & 2 的超图实现
│   ├── convert_requirement.py       #   输入任意新需求 -> 内部标准需求 + 待澄清项（支持离线/DeepSeek/vLLM）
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
└── scripts/                         # 仓库维护工具（密钥泄漏扫描、论文一键下载）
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

```bash
# 1. 运行 30 题三组对照评测（离线即跑，无需 API）
cd benchmark_dataset_eval
python3 build_dataset.py
python3 run_full_benchmark.py

# 2. 输入任意车企新需求 -> 转换为内部标准工程需求（离线可直接跑；配置 .env 自动启用大模型）
cd ../audio_algo_adaptation_demo
python3 convert_requirement.py "希望高速粗糙路面胎噪明显降低，且主副驾听导航和看视频互不打扰"

# 3. 如需接入 DeepSeek 或公司内网自部署 Qwen/DeepSeek (vLLM / Ollama)
cp .env.example .env
# 编辑 .env 填入 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL 后重新运行即可

# 4. 可选：一键下载 11 篇参考论文 PDF 到本地 papers/
cd ..
python3 scripts/download_papers.py
```

---

## 四、防密钥泄漏规范

- 所有密钥只放本地 `.env` 或系统环境变量，严禁写入代码或提交到 Git；
- 仓库已内置提交前检查脚本 [scripts/check_secrets.py](./scripts/check_secrets.py)（并在本地挂入 `.git/hooks/pre-commit`），每次 `git commit` 自动拦截疑似 API Key、Token 或 `.env` 文件。
