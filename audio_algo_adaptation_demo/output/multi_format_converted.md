# 车企新需求 → 内部标准需求 转换结果

> 运行模式：**离线确定性模式 (零 API / OG-RAG 超图 + 规则展开)**

## XLSX-AUD-01（OEM_D_Audio_SOR）
- **外部来源文件**：`OEM_D_Audio_SOR.xlsx [Sheet:Audio_Algo] / Row 2`
- **车企原始新需求**：[座舱沉浸声学] 希望全车营造3D天空全景沉浸环绕声场，但受造型限制暂不打算在顶棚开孔装天空喇叭。（备注: 重点评估降级效果）
- **OG-RAG 命中的内部算法本体**：`ALGO-SS3D`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `XLSX-AUD-01-INT-01` | 软件算法 / Audio DSP | 集成并标定 SpatialSurround 3D（三维沉浸环绕声算法）（降级方案：SS3D-2D / 虚拟高度环绕模式（无物理天空声道）（因客户明确不布置顶棚天空喇叭）） | DSP 预算 140 MIPS / 1.1 MB；功放独立通道 >= 10 路 | 满血喇叭拓扑: FRONT_WOOFER, FRONT_MID, CENTER, REAR_COAX, SURROUND_REAR, ROOF_HEIGHT；降级最低拓扑: FRONT_WOOFER, FRONT_MID, CENTER, REAR_COAX, SURROUND_REAR | `E-ALGO-ALGO-SS3D (internal_algo_ontology.json (ALGO-SS3D))` |

## XLSX-AUD-02（OEM_D_Audio_SOR）
- **外部来源文件**：`OEM_D_Audio_SOR.xlsx [Sheet:Audio_Algo] / Row 3`
- **车企原始新需求**：[座舱沉浸声学] 前排主副驾需要双区独立私密听音功能，主驾导航播报和副驾看视频互不打扰。（备注: 需核对头枕通道）
- **OG-RAG 命中的内部算法本体**：`ALGO-SEAT-ZONE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `XLSX-AUD-02-INT-01` | 软件算法 / Audio DSP | 集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法）（完整版方案） | DSP 预算 95 MIPS / 0.7 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: HEADREST_DRIVER, HEADREST_PASSENGER；降级最低拓扑: HEADREST_DRIVER | `E-ALGO-ALGO-SEAT-ZONE (internal_algo_ontology.json (ALGO-SEAT-ZONE))` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【双区声区硬件待确认】实现主副驾双区独立需副驾同样配置 2 颗独立通道头枕喇叭（共占 4 路功放），需确认副驾座椅选装配置。

## XLSX-SAFE-01（OEM_D_Audio_SOR）
- **外部来源文件**：`OEM_D_Audio_SOR.xlsx [Sheet:Safety_AVAS] / Row 2`
- **车企原始新需求**：[主动安全声学] 纯电车型需配置随油门线性变化的运动模拟声浪，同时满足低速行人警示音AVAS法规。
- **OG-RAG 命中的内部算法本体**：`ALGO-ESE-AVAS, ALGO-ACTIVENX-RNC`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `XLSX-SAFE-01-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX ESE + AVAS（车内声浪模拟与车外行人提示音）（完整版方案） | DSP 预算 45 MIPS / 0.35 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_WOOFER, SUBWOOFER, EXT_AVAS_SPEAKER；降级最低拓扑: FRONT_WOOFER, EXT_AVAS_SPEAKER | `E-ALGO-ALGO-ESE-AVAS (internal_algo_ontology.json (ALGO-ESE-AVAS))` |
| `XLSX-SAFE-01-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ESE-AVAS 提供配套传感器、总线延迟与安全通道支撑 | external_avas_safety_channel >= 1ch（车外 AVAS 需具备独立安全功放通道）；canfd_vehicle_signal_ms <= 20ms（油门/车速 CAN-FD 信号刷新周期需 <=20ms 以防声浪滞后） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ESE-AVAS -> 传感器与总线约束(sensor_requirements)` |
| `XLSX-SAFE-01-INT-03` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX RNC（主动路噪消除算法）（完整版方案） | DSP 预算 180 MIPS / 1.4 MB；功放独立通道 >= 6 路 | 满血喇叭拓扑: FRONT_WOOFER, REAR_COAX, SUBWOOFER；降级最低拓扑: FRONT_WOOFER, REAR_COAX | `E-ALGO-ALGO-ACTIVENX-RNC (internal_algo_ontology.json (ALGO-ACTIVENX-RNC))` |
| `XLSX-SAFE-01-INT-04` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑 | chassis_accelerometers >= 4pcs（全车4轮路噪参考需至少 4 颗底盘三轴加速度计）；cabin_error_mics >= 4pcs（座舱需至少 4 颗误差参考麦克风）；a2b_loop_latency_ms <= 1.5ms（A2B 传感与音频回传延迟需 <=1.5ms） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ACTIVENX-RNC -> 传感器与总线约束(sensor_requirements)` |
| `XLSX-SAFE-01-INT-05` | 系统资源与平台架构（跨算法核算） | 核算 2 项叠加算法的总 DSP 算力、内存及功放独立通道余量 | 本次转换涉及算法合计需 DSP >= 225 MIPS、RAM >= 1.75 MB | 客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量 | `多算法超边资源聚合核算 (KAG 规则层)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【RNC 指标缺失】车企未明确 30-300Hz 目标降噪量（dB）与测试路面/车速工况，需确认是否按基线 >=5dB 验收。
  - 【RNC 传感器待确认】需确认前后桥悬架是否预留 >=4 颗三轴加速度计及座舱 >=4 颗误差麦。
  - 【平台基线缺失】车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。

## OEM_E_Cock-P01（OEM_E_Cockpit_RFQ）
- **外部来源文件**：`OEM_E_Cockpit_RFQ.docx [Paragraph #1]`
- **车企原始新需求**：1. 高速粗糙路面工况下要求实现全车 RNC 主动路噪消除 >=6dB，目前平台仅有 12 路功放和 2 颗前桥加速度计。
- **OG-RAG 命中的内部算法本体**：`ALGO-ACTIVENX-RNC`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OEM_E_Cock-P01-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX RNC（主动路噪消除算法）（受限降级：前排主降噪 RNC-Lite 模式（客户仅提供 2 颗加速度计，满血需 >=4 颗）） | 30-300Hz 路噪消除目标 >= 6.0 dB；DSP 预算 180 MIPS / 1.4 MB；功放独立通道 >= 6 路 | 满血喇叭拓扑: FRONT_WOOFER, REAR_COAX, SUBWOOFER；降级最低拓扑: FRONT_WOOFER, REAR_COAX | `E-ALGO-ALGO-ACTIVENX-RNC (internal_algo_ontology.json (ALGO-ACTIVENX-RNC))` |
| `OEM_E_Cock-P01-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑 | chassis_accelerometers >= 4pcs（全车4轮路噪参考需至少 4 颗底盘三轴加速度计）；cabin_error_mics >= 4pcs（座舱需至少 4 颗误差参考麦克风）；a2b_loop_latency_ms <= 1.5ms（A2B 传感与音频回传延迟需 <=1.5ms） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ACTIVENX-RNC -> 传感器与总线约束(sensor_requirements)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【RNC 指标与硬件冲突】客户要求 >=6.0dB 但仅配 2 颗加速度计，需与客户对齐：补齐后桥 2 颗加速度计，或将降噪验收指标降为 2.5~3.5dB。

## DOCX-REQ-01（OEM_E_Cockpit_RFQ）
- **外部来源文件**：`OEM_E_Cockpit_RFQ.docx [Table#1] / Row 2`
- **车企原始新需求**：针对车载蓝牙和在线流媒体压缩音源，要求实现实时音质修复与高频细节还原。
- **OG-RAG 命中的内部算法本体**：`ALGO-AUDIO-RESTORE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DOCX-REQ-01-INT-01` | 软件算法 / Audio DSP | 集成并标定 AudioRestore（有损压缩音源实时修复算法）（完整版方案） | DSP 预算 35 MIPS / 0.25 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_TWEETER, FRONT_MID, FRONT_WOOFER；降级最低拓扑: FRONT_WOOFER | `E-ALGO-ALGO-AUDIO-RESTORE (internal_algo_ontology.json (ALGO-AUDIO-RESTORE))` |

## REQIF-AUD-101（OEM_F_DOORS_Export）
- **外部来源文件**：`OEM_F_DOORS_Export.reqif [SPEC-OBJECT:DOORS-OBJ-101]`
- **车企原始新需求**：要求具备主动路噪抵消(RNC)功能压制30-300Hz路面轰鸣，同时支持主驾头枕独立导航播报。
- **OG-RAG 命中的内部算法本体**：`ALGO-ACTIVENX-RNC, ALGO-SEAT-ZONE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQIF-AUD-101-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX RNC（主动路噪消除算法）（完整版方案） | DSP 预算 180 MIPS / 1.4 MB；功放独立通道 >= 6 路 | 满血喇叭拓扑: FRONT_WOOFER, REAR_COAX, SUBWOOFER；降级最低拓扑: FRONT_WOOFER, REAR_COAX | `E-ALGO-ALGO-ACTIVENX-RNC (internal_algo_ontology.json (ALGO-ACTIVENX-RNC))` |
| `REQIF-AUD-101-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑 | chassis_accelerometers >= 4pcs（全车4轮路噪参考需至少 4 颗底盘三轴加速度计）；cabin_error_mics >= 4pcs（座舱需至少 4 颗误差参考麦克风）；a2b_loop_latency_ms <= 1.5ms（A2B 传感与音频回传延迟需 <=1.5ms） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ACTIVENX-RNC -> 传感器与总线约束(sensor_requirements)` |
| `REQIF-AUD-101-INT-03` | 软件算法 / Audio DSP | 集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法）（单区方案：仅主驾独立头枕声区（主驾导航/通话私密播报）） | DSP 预算 95 MIPS / 0.7 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: HEADREST_DRIVER, HEADREST_PASSENGER；降级最低拓扑: HEADREST_DRIVER | `E-ALGO-ALGO-SEAT-ZONE (internal_algo_ontology.json (ALGO-SEAT-ZONE))` |
| `REQIF-AUD-101-INT-04` | 系统资源与平台架构（跨算法核算） | 核算 2 项叠加算法的总 DSP 算力、内存及功放独立通道余量 | 本次转换涉及算法合计需 DSP >= 275 MIPS、RAM >= 2.1 MB | 客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量 | `多算法超边资源聚合核算 (KAG 规则层)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【RNC 指标缺失】车企未明确 30-300Hz 目标降噪量（dB）与测试路面/车速工况，需确认是否按基线 >=5dB 验收。
  - 【RNC 传感器待确认】需确认前后桥悬架是否预留 >=4 颗三轴加速度计及座舱 >=4 颗误差麦。
  - 【平台基线缺失】车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。

## OEM_G_Emai-L01（OEM_G_Email_Memo）
- **外部来源文件**：`OEM_G_Email_Memo.md / Line 5`
- **车企原始新需求**：希望新款纯电轿跑具备随油门踏板线性变化的运动模拟声浪，并满足车外低速行人警示音 AVAS 法规。
- **OG-RAG 命中的内部算法本体**：`ALGO-ESE-AVAS`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OEM_G_Emai-L01-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX ESE + AVAS（车内声浪模拟与车外行人提示音）（完整版方案） | DSP 预算 45 MIPS / 0.35 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_WOOFER, SUBWOOFER, EXT_AVAS_SPEAKER；降级最低拓扑: FRONT_WOOFER, EXT_AVAS_SPEAKER | `E-ALGO-ALGO-ESE-AVAS (internal_algo_ontology.json (ALGO-ESE-AVAS))` |
| `OEM_G_Emai-L01-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ESE-AVAS 提供配套传感器、总线延迟与安全通道支撑 | external_avas_safety_channel >= 1ch（车外 AVAS 需具备独立安全功放通道）；canfd_vehicle_signal_ms <= 20ms（油门/车速 CAN-FD 信号刷新周期需 <=20ms 以防声浪滞后） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ESE-AVAS -> 传感器与总线约束(sensor_requirements)` |

## OEM_G_Emai-L02（OEM_G_Email_Memo）
- **外部来源文件**：`OEM_G_Email_Memo.md / Line 6`
- **车企原始新需求**：同时希望优化蓝牙流媒体压缩音源的高频细节还原，提升中高频听感清晰度。
- **OG-RAG 命中的内部算法本体**：`ALGO-AUDIO-RESTORE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OEM_G_Emai-L02-INT-01` | 软件算法 / Audio DSP | 集成并标定 AudioRestore（有损压缩音源实时修复算法）（完整版方案） | DSP 预算 35 MIPS / 0.25 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_TWEETER, FRONT_MID, FRONT_WOOFER；降级最低拓扑: FRONT_WOOFER | `E-ALGO-ALGO-AUDIO-RESTORE (internal_algo_ontology.json (ALGO-AUDIO-RESTORE))` |
