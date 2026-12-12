# Tier-1音响算法适配度 & 新需求转换 Demo（OG-RAG 本体超图 + 实体建模）

本目录演示一套**零数据库、零第三方依赖、可选接大模型 API**的原型，直接验证：
1. **输入一条新的车企需求 → 自动转换成内部标准工程需求（含隐含硬件前置展开 + 待澄清清单 Open Points）**；
2. **A/B 量化对比：本体超图（OG-RAG）相比传统固定字数切分 RAG 的优势**。

---

## 一、核心脚本与一键运行

所有脚本仅用 Python 3 标准库，无需 `pip install`，也不强制要求 API Key：

```bash
cd <repo-root>/audio_algo_adaptation_demo

# 1. 运行「新需求转换器」（批量测试 4 条新车企需求）
python3 convert_requirement.py

#    或者直接输入任意一句新需求实时转换：
python3 convert_requirement.py "希望高速粗糙路面胎噪明显降低，且主副驾听导航和看视频互不打扰"

# 2. 运行「传统固定切分 RAG vs OG-RAG 本体超图」A/B 对比评测
python3 benchmark_chunk_vs_ograg.py

# 3. 运行「三张车企表联动 -> 音响算法适配度与系统级算力/通道核算」
python3 run_adaptation_check.py

# 4. 单独查看 OG-RAG 论文 Algorithm 1/2 超图构建与检索过程
python3 og_rag_adapted.py
```

---

## 二、什么时候需要接 API？怎么接？

- **当前阶段（验证实体建模、跑 A/B 对比、给 Mentor 演示）**：**不需要 API**，离线确定性模式即可完整跑通。
- **接入真实杂乱文档阶段**：只需配置 3 个环境变量（支持 OpenAI / DeepSeek / 通义千问 / Azure / 公司内部 OpenAI 兼容网关），`convert_requirement.py` 会自动切换为 **OG-RAG + 大模型润色增强模式**：

```bash
export LLM_API_KEY="你的密钥"
export LLM_BASE_URL="https://你的兼容接口地址/v1"
export LLM_MODEL="你的模型名"
python3 convert_requirement.py "你的任意新车企需求..."
```

---

## 三、目录产物一览

- `input_oem_tables/`：模拟车企发来的 3 张 Excel 风格 CSV 表（喇叭清单、功放/DSP/传感器表、算法需求表）
- `internal_algo_ontology.json`：内部音响算法本体知识（标准名、别名、必备/降级喇叭、传感器约束、DSP MIPS/RAM）
- `output/converted_internal_requirements.md` & `.csv`：新需求转换成内部标准需求的评审单与 Excel 表格
- `output/ab_benchmark_report.md` & `.csv`：传统切分 vs OG-RAG 量化 A/B 评测报告与失败案例剖析
- `output/og_rag_hypergraph.json`：OG-RAG 展平后的完整本体超图结构
- `output/音响算法适配度评估报告.md`：三表联动适配度 + DSP 算力/功放通道系统级预警报告
