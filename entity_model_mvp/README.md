# 车企需求 → 内部产品规格：无数据库实体建模 MVP（V0.1）

本项目基于 **OG-RAG（本体超图）+ OMD-GraphRAG（本体引导抽取）+ KAG（确定性规则核验）+ Graphiti（版本状态隔离）** 思想，构建了一套**零数据库、纯本地文件、纯 Python 标准库可运行**的实体建模与需求转换演示样例，方便直接拿给 Mentor 评审实体粒度与转换口径。

> **数据来源说明**：样例数据均基于公开汽车行业标准（ISO 16750-2/-4、LV 124、ISO 26262、ISO 14229 UDS、ISO 11898-2 CAN-FD、A2B）与公开汽车Tier-1产品技术资料（AutoDisplay、AutoVision、AutoCDC、AutoAudioSW）合成整理，仅用于实体模型设计与流程演示；后续直接替换为公司真实脱敏文档即可。

---

## 一、核心实体模型（ER 关系图）

```mermaid
erDiagram
    OEMRequirement ||--o{ MetricConstraint : "contains (需求约束)"
    OEMRequirement }o--o{ CanonicalConcept : "maps_to (术语归一)"
    InternalSpec }o--o{ CanonicalConcept : "implements (能力归属)"
    InternalSpec ||--o{ MetricConstraint : "provides (基线能力)"
    InternalSpec }o--o{ InternalSpec : "depends_on / conflicts_with"
```

### 四个关键设计点（推荐和 Mentor 重点对齐）
1. **增加 `CanonicalConcept` 中间标准层**（`data/concepts.json`）：用 `oem_aliases` 把德系、新势力、合资车企的不同黑话（例如“路噪主动抵消 / 静谧座舱降噪 / RNC”）统一锚定到公司标准概念，避免 N×M 点对点维护。
2. **数值与工况条件强绑定**（`MetricConstraint`）：把 `metric_name + operator + value + unit + condition + standard_ref` 锁在一起，绝不切碎，避免出现“只看到 45W 却丢了 14.4V/4Ω 条件”。
3. **版本状态隔离**（`status: active / deprecated`）：样例中故意放了一条旧版功放规格 `SPEC-AMP-GEN3-001-OLD (deprecated)`，引擎默认只命中 `active` 基线，防止历史口径污染。
4. **硬指标用确定性代码算，不用 LLM 猜**：`>= / <= / range / enum / boolean` 全部代码算精确 Gap（例如 `12ch vs 8ch` 差 4 通道、`+105°C vs +85°C` 上限差 20°C），LLM 只负责前置的非结构化文本→实体抽取，以及后置的自然语言润色。

---

## 二、目录结构

- [ontology/schema.py](./ontology/schema.py)：V0.1 实体模型定义（4 类核心实体 + 核验与报告输出结构）
- [data/concepts.json](./data/concepts.json)：10 个汽车座舱/声学/车规标准概念及多车企别名词典
- [data/internal_product_specs.json](./data/internal_product_specs.json)：12 条模拟内部产品规格（含版本废弃、依赖关系与定制说明）
- [data/oem_requirements_sample.json](./data/oem_requirements_sample.json)：10 条仿真车企需求（涵盖完全满足、黑话归一、硬指标 Gap、前置依赖触发等场景）
- [run_mapper.py](./run_mapper.py)：零依赖映射转换脚本
- `output/`：运行后自动生成的评审报告与 Excel 可直接打开的合规矩阵

---

## 三、一键运行

```bash
cd <repo-root>/entity_model_mvp
python3 run_mapper.py
```

运行后会生成 3 份产物：
- `output/mapping_report.md`：带统计、总览表、逐条规则对比与原文溯源的清晰评审报告
- `output/compliance_matrix.csv`：带 UTF-8 BOM，Excel 双击直接打开的合规映射矩阵
- `output/mapping_result.json`：结构化 JSON 结果（后续可直接喂给 LLM 做摘要或对接前端）

---

## 四、后续接入真实业务数据怎么演进？
1. **和 Mentor 评审 `ontology/schema.py`**：增删贴合你们实际产品线的字段（比如加上 `owner_team`、`bom_impact`、`aspice_level`、`delivery_phase`）。
2. **加一层“文档 → JSON 实体”抽取脚本**：把真实 Excel/PDF/Word 车企需求表与内部规格书，用公司内部大模型 + Structured Output 批量抽成 `oem_requirements.json` 和 `internal_specs.json`。
3. **补强 LLM 语义判定**：对纯文本功能描述或工况条件差异（规则引擎标为 `CONDITIONAL` 的条目），再调 LLM 做二次语义核验与改写建议。
