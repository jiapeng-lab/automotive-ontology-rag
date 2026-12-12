# 30 题分级数据集 A/B/C 三组对照评测报告（v1.0）

> **实验设置**：知识库包含 **10 个车载音响算法 + 3 档车型硬件平台（经济/主力/旗舰）**（规格手册约 9792 字），评测集包含 **30 条 5 分层真实风格车企需求**（见 `dataset/oem_eval_dataset_30_Excel可打开.csv`）。三组方案使用**完全相同的知识与 TF-IDF 相似度函数**，传统切分给 **Top-5** 预算，OG-RAG 仅用 **最多 3 条超边（更少字数）**。

## 一、总体量化对比（30 题汇总）

| 评测指标 | Baseline-1：传统小切块<br>(180字 / Top-5) | Baseline-2：传统大切块<br>(400字 / Top-5) | Ours：OG-RAG 本体超图<br>(Greedy Set-Cover / Top-3) | 相比最佳切分提升 |
| :--- | :---: | :---: | :---: | :---: |
| **关键事实平均召回率 (Fact Recall)** | 53.7% | 82.8% | **96.2%** | **+13.4 pp** |
| **单题事实 100% 完整无截断率** | 13.3% (4/30) | 40.0% (12/30) | **90.0% (27/30)** | **+50.0 pp** |
| **平均召回上下文字符数** | 892 字 | 1978 字 | **1954 字** | **与 Chunk-400 同等上下文预算** |

## 二、按 5 个难度分层拆解（一眼看出差距随复杂度迅速拉大）

| 难度分层（每层 6 题） | Baseline-1 (180字)<br>事实召回 / 完整率 | Baseline-2 (400字)<br>事实召回 / 完整率 | Ours (OG-RAG)<br>事实召回 / 完整率 |
| :--- | :---: | :---: | :---: |
| Tier1_单算法黑话与约束 | 58.3% / 0% | 81.7% / 50% | **100.0% / 100%** |
| Tier2_降级边界与升级条件 | 91.7% / 67% | 95.8% / 83% | **100.0% / 100%** |
| Tier3_双诉求复合需求 | 33.3% / 0% | 75.0% / 17% | **100.0% / 100%** |
| Tier4_三诉求高密度复合 | 41.7% / 0% | 75.0% / 0% | **94.4% / 83%** |
| Tier5_跨表车型平台适配 | 43.3% / 0% | 86.7% / 50% | **86.7% / 67%** |

## 三、30 题逐题对比明细

| 题号 | 分层 | Chunk-180 | Chunk-400 | OG-RAG | OG-RAG 命中超边 | OG-RAG 遗漏 |
| :---: | :--- | :---: | :---: | :---: | :--- | :--- |
| `T1-01` | Tier1_单算法黑话与约束 | 3/5 (60%) | 5/5 (100%) | **5/5 (100%)** | `ALGO-ICC, ALGO-ACTIVENX-ANC, ALGO-ACTIVENX-RNC` | 无 |
| `T1-02` | Tier1_单算法黑话与约束 | 3/5 (60%) | 5/5 (100%) | **5/5 (100%)** | `ALGO-VIRTUAL-HALL, ALGO-SEAT-ZONE, PLAT-FLAGSHIP` | 无 |
| `T1-03` | Tier1_单算法黑话与约束 | 3/5 (60%) | 3/5 (60%) | **5/5 (100%)** | `ALGO-ACTIVENX-ANC, PLAT-FLAGSHIP, ALGO-ACTIVENX-RNC` | 无 |
| `T1-04` | Tier1_单算法黑话与约束 | 3/5 (60%) | 5/5 (100%) | **5/5 (100%)** | `ALGO-SSVC-DEQ, ALGO-SEAT-ZONE, ALGO-ACTIVENX-ANC` | 无 |
| `T1-05` | Tier1_单算法黑话与约束 | 3/5 (60%) | 4/5 (80%) | **5/5 (100%)** | `ALGO-DOLBY-ATMOS, ALGO-SS3D, ALGO-SEAT-ZONE` | 无 |
| `T1-06` | Tier1_单算法黑话与约束 | 2/4 (50%) | 2/4 (50%) | **4/4 (100%)** | `ALGO-AUDIO-RESTORE, ALGO-SS3D, ALGO-ACTIVENX-RNC` | 无 |
| `T2-01` | Tier2_降级边界与升级条件 | 4/4 (100%) | 4/4 (100%) | **4/4 (100%)** | `ALGO-DOLBY-ATMOS, ALGO-SS3D, PLAT-FLAGSHIP` | 无 |
| `T2-02` | Tier2_降级边界与升级条件 | 4/4 (100%) | 4/4 (100%) | **4/4 (100%)** | `ALGO-SS3D, ALGO-DOLBY-ATMOS, PLAT-MID` | 无 |
| `T2-03` | Tier2_降级边界与升级条件 | 3/4 (75%) | 3/4 (75%) | **4/4 (100%)** | `ALGO-ACTIVENX-RNC, PLAT-ENTRY, PLAT-FLAGSHIP` | 无 |
| `T2-04` | Tier2_降级边界与升级条件 | 4/4 (100%) | 4/4 (100%) | **4/4 (100%)** | `ALGO-SEAT-ZONE, PLAT-ENTRY, PLAT-MID` | 无 |
| `T2-05` | Tier2_降级边界与升级条件 | 4/4 (100%) | 4/4 (100%) | **4/4 (100%)** | `ALGO-ICC, ALGO-SSVC-DEQ, ALGO-ACTIVENX-ANC` | 无 |
| `T2-06` | Tier2_降级边界与升级条件 | 3/4 (75%) | 4/4 (100%) | **4/4 (100%)** | `ALGO-AUDIO-RESTORE, PLAT-ENTRY, ALGO-SS3D` | 无 |
| `T3-01` | Tier3_双诉求复合需求 | 2/6 (33%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-SEAT-ZONE, ALGO-ACTIVENX-RNC, ALGO-SS3D` | 无 |
| `T3-02` | Tier3_双诉求复合需求 | 3/6 (50%) | 6/6 (100%) | **6/6 (100%)** | `ALGO-SS3D, ALGO-VIRTUAL-HALL, ALGO-ACTIVENX-RNC` | 无 |
| `T3-03` | Tier3_双诉求复合需求 | 3/6 (50%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-ACTIVENX-ANC, ALGO-ICC, ALGO-ACTIVENX-RNC` | 无 |
| `T3-04` | Tier3_双诉求复合需求 | 1/6 (17%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-SSVC-DEQ, ALGO-ESE-AVAS, PLAT-FLAGSHIP` | 无 |
| `T3-05` | Tier3_双诉求复合需求 | 2/6 (33%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-DOLBY-ATMOS, ALGO-AUDIO-RESTORE, ALGO-SS3D` | 无 |
| `T3-06` | Tier3_双诉求复合需求 | 1/6 (17%) | 5/6 (83%) | **6/6 (100%)** | `ALGO-SEAT-ZONE, ALGO-ESE-AVAS, ALGO-SS3D` | 无 |
| `T4-01` | Tier4_三诉求高密度复合 | 2/6 (33%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-ACTIVENX-RNC, ALGO-SEAT-ZONE, ALGO-ESE-AVAS` | 无 |
| `T4-02` | Tier4_三诉求高密度复合 | 3/6 (50%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-SS3D, ALGO-VIRTUAL-HALL, ALGO-AUDIO-RESTORE` | 无 |
| `T4-03` | Tier4_三诉求高密度复合 | 3/6 (50%) | 5/6 (83%) | **6/6 (100%)** | `ALGO-SSVC-DEQ, ALGO-ICC, ALGO-ACTIVENX-RNC` | 无 |
| `T4-04` | Tier4_三诉求高密度复合 | 2/6 (33%) | 4/6 (67%) | **6/6 (100%)** | `ALGO-DOLBY-ATMOS, ALGO-SEAT-ZONE, ALGO-ACTIVENX-ANC` | 无 |
| `T4-05` | Tier4_三诉求高密度复合 | 3/6 (50%) | 5/6 (83%) | **6/6 (100%)** | `ALGO-SSVC-DEQ, ALGO-ESE-AVAS, ALGO-AUDIO-RESTORE` | 无 |
| `T4-06` | Tier4_三诉求高密度复合 | 2/6 (33%) | 5/6 (83%) | **4/6 (67%)** | `ALGO-ICC, ALGO-SS3D, ALGO-SEAT-ZONE` | ESE、ESE算力 |
| `T5-01` | Tier5_跨表车型平台适配 | 3/5 (60%) | 5/5 (100%) | **5/5 (100%)** | `PLAT-ENTRY, ALGO-ACTIVENX-RNC, PLAT-FLAGSHIP` | 无 |
| `T5-02` | Tier5_跨表车型平台适配 | 2/5 (40%) | 5/5 (100%) | **2/5 (40%)** | `ALGO-DOLBY-ATMOS, ALGO-SEAT-ZONE, ALGO-SS3D` | 平台、12路功放、450MIPS |
| `T5-03` | Tier5_跨表车型平台适配 | 3/5 (60%) | 4/5 (80%) | **5/5 (100%)** | `ALGO-ACTIVENX-RNC, PLAT-FLAGSHIP, ALGO-DOLBY-ATMOS` | 无 |
| `T5-04` | Tier5_跨表车型平台适配 | 2/5 (40%) | 3/5 (60%) | **5/5 (100%)** | `PLAT-ENTRY, ALGO-ICC, PLAT-FLAGSHIP` | 无 |
| `T5-05` | Tier5_跨表车型平台适配 | 2/5 (40%) | 5/5 (100%) | **5/5 (100%)** | `PLAT-MID, ALGO-SS3D, ALGO-VIRTUAL-HALL` | 无 |
| `T5-06` | Tier5_跨表车型平台适配 | 1/5 (20%) | 4/5 (80%) | **4/5 (80%)** | `PLAT-FLAGSHIP, PLAT-ENTRY, PLAT-MID` | RNC算法 |