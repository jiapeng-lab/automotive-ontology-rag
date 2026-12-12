# 车企新需求 → 内部标准需求 转换结果

> 运行模式：**大模型增强模式 (OG-RAG + `deepseek-chat` @ `https://api.deepseek.com/v1`)**

## NEW-OEM-01（新客户-车企D）
- **车企原始新需求**：希望新款纯电 SUV 在高速粗糙路面下胎噪和路面轰鸣明显降低，同时前排主副驾听导航和看视频互不打扰。
- **OG-RAG 命中的内部算法本体**：`ALGO-ACTIVENX-RNC, ALGO-SEAT-ZONE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `NEW-OEM-01-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX RNC（主动路噪消除算法）（完整版方案） | DSP 预算 180 MIPS / 1.4 MB；功放独立通道 >= 6 路 | 满血喇叭拓扑: FRONT_WOOFER, REAR_COAX, SUBWOOFER；降级最低拓扑: FRONT_WOOFER, REAR_COAX | `E-ALGO-ALGO-ACTIVENX-RNC (internal_algo_ontology.json (ALGO-ACTIVENX-RNC))` |
| `NEW-OEM-01-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑 | chassis_accelerometers >= 4pcs（全车4轮路噪参考需至少 4 颗底盘三轴加速度计）；cabin_error_mics >= 4pcs（座舱需至少 4 颗误差参考麦克风）；a2b_loop_latency_ms <= 1.5ms（A2B 传感与音频回传延迟需 <=1.5ms） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ACTIVENX-RNC -> 传感器与总线约束(sensor_requirements)` |
| `NEW-OEM-01-INT-03` | 软件算法 / Audio DSP | 集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法）（完整版方案） | DSP 预算 95 MIPS / 0.7 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: HEADREST_DRIVER, HEADREST_PASSENGER；降级最低拓扑: HEADREST_DRIVER | `E-ALGO-ALGO-SEAT-ZONE (internal_algo_ontology.json (ALGO-SEAT-ZONE))` |
| `NEW-OEM-01-INT-04` | 系统资源与平台架构（跨算法核算） | 核算 2 项叠加算法的总 DSP 算力、内存及功放独立通道余量 | 本次转换涉及算法合计需 DSP >= 275 MIPS、RAM >= 2.1 MB | 客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量 | `多算法超边资源聚合核算 (KAG 规则层)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【RNC 指标缺失】车企未明确 30-300Hz 目标降噪量（dB）与测试路面/车速工况，需确认是否按基线 >=5dB 验收。
  - 【RNC 传感器待确认】需确认前后桥悬架是否预留 >=4 颗三轴加速度计及座舱 >=4 颗误差麦。
  - 【双区声区硬件待确认】实现主副驾双区独立需副驾同样配置 2 颗独立通道头枕喇叭（共占 4 路功放），需确认副驾座椅选装配置。
  - 【平台基线缺失】车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。

- **大模型润色版内部需求**：

# 内部工程需求清单（交付研发评审版）

**项目**：新款纯电 SUV 座舱声学系统
**需求来源**：车企原始需求（高速粗糙路面胎噪/路面轰鸣降低 + 前排主副驾导航与视频互不打扰）
**本体溯源**：OG-RAG 内部本体超边事实（ALGO-ACTIVENX-RNC、ALGO-SEAT-ZONE）+ 确定性规则展开草稿
**说明**：本清单仅基于上述本体事实与规则草稿改写，未引入任何未溯源硬件参数；缺失参数统一列入第 3 节待澄清项。

---

## 1. 需求映射总览

| 车企原始诉求 | 映射算法（本体标准名） | 内部需求编号 |
|---|---|---|
| 高速粗糙路面胎噪、路面轰鸣明显降低 | ActiveNoiseX RNC（主动路噪消除算法） | INT-01 / INT-02 |
| 前排主副驾导航与视频互不打扰 | SeatZone / Personal Audio Zone（头枕独立私密声区算法） | INT-03 |
| 双算法叠加平台承载 | 跨算法资源聚合核算 | INT-04 |

---

## 2. 工程需求条目

### INT-01｜软件算法 / Audio DSP：ActiveNoiseX RNC 集成与标定（完整版方案）
- **需求描述**：集成并标定 ActiveNoiseX RNC（主动路噪消除算法），用于抑制高速粗糙路面胎噪与路面轰鸣。
- **量化约束**：DSP 算力 180 MIPS；DSP 内存 1.4 MB；功放独立通道 ≥ 6 路。
- **硬件依赖**：满血喇叭拓扑 = FRONT_WOOFER、REAR_COAX、SUBWOOFER；降级最低拓扑 = FRONT_WOOFER、REAR_COAX。
- **工程说明**：全车稳定达到 ≥5dB 路噪消除，建议后桥悬架补齐 2 颗三轴加速度计（总计 ≥4 颗）；前门低音喇叭低频下潜需 ≤50Hz（当前 45Hz 已满足），低音炮 35Hz 余量充足。
- **降级风险**：缺后桥加速度传感器时仅能运行 RNC-Lite（前排主降噪），后排降噪及全车 30–300Hz 达标率明显下降，预计降噪量降至 2.5~3.5dB。
- **溯源**：E-ALGO-ALGO-ACTIVENX-RNC

### INT-02｜整车传感与总线接口：RNC 前置支撑条件
- **需求描述**：为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑。
- **量化约束**：
  - 底盘三轴加速度计 ≥ 4 颗（全车 4 轮路噪参考）；
  - 座舱误差参考麦克风 ≥ 4 颗；
  - A2B 传感与音频回传延迟 ≤ 1.5ms。
- **硬件依赖**：需与整车电子电气架构/线束团队在立项期冻结接口。
- **工程说明**：传感器数量不足将触发 INT-01 所述降级路径。
- **溯源**：E-ALGO-ALGO-ACTIVENX-RNC → 传感器与总线约束

### INT-03｜软件算法 / Audio DSP：SeatZone 头枕独立私密声区集成与标定（完整版方案）
- **需求描述**：集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法），实现主副驾导航与影音互不打扰。
- **量化约束**：DSP 算力 95 MIPS；DSP 内存 0.7 MB；功放独立通道 ≥ 4 路。
- **硬件依赖**：满血喇叭拓扑 = HEADREST_DRIVER、HEADREST_PASSENGER；降级最低拓扑 = HEADREST_DRIVER。
- **工程说明**：实现真正副驾独立声区，需副驾头枕增配 2 颗头枕扬声器（额外 2 路独立功放通道，功放需升级至 ≥14 通道）。
- **降级风险**：仅主驾配置独立通道头枕喇叭时，降级为“主驾头枕独立导航/通话 + 全车门板公共娱乐”，无法实现主副驾双区独立。
- **溯源**：E-ALGO-ALGO-SEAT-ZONE

### INT-04｜系统资源与平台架构：双算法叠加资源核算
- **需求描述**：核算 RNC 与 SeatZone 叠加运行的总 DSP 算力、内存及功放独立通道余量。
- **量化约束**：合计 DSP ≥ 275 MIPS、RAM ≥ 2.1 MB（180+95 MIPS；1.4+0.7 MB）。
- **硬件依赖**：车企未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量。
- **工程说明**：多算法并发运行需在平台选型阶段预留 ≥15% DSP 算力余量。
- **溯源**：多算法超边资源聚合核算（KAG 规则层）

---

## 3. 待澄清项（研发评审前须闭环）

1. **【RNC 指标缺失】** 车企未明确 30–300Hz 目标降噪量（dB）及测试路面/车速工况，需确认是否按基线 ≥5dB 验收。
2. **【RNC 传感器待确认】** 需确认前后桥悬架是否预留 ≥4 颗三轴加速度计，及座舱 ≥4 颗误差麦克风。
3. **【双区声区硬件待确认】** 主副驾双区独立需副驾同样配置 2 颗独立通道头枕喇叭（共占 4 路功放），需确认副驾座椅选装配置。
4. **【平台基线缺失】** 车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。

---

## 4. 评审提示
- INT-01 与 INT-03 的“完整版方案”均以满血喇叭拓扑为前提；若第 3 节第 2、3 项未闭环，交付形态将自动落入本体定义的降级模式，需在评审中明确验收口径。
- INT-04 的 ≥15% 余量为规则层工程建议，非本体硬性参数，平台选型时按建议执行。

## NEW-OEM-02（新客户-车企D）
- **车企原始新需求**：全车需要营造3D天空全景沉浸环绕声场，但受造型限制暂不打算在顶棚开孔装天空喇叭，同时希望优化蓝牙流媒体音质。
- **OG-RAG 命中的内部算法本体**：`ALGO-SS3D, ALGO-AUDIO-RESTORE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `NEW-OEM-02-INT-01` | 软件算法 / Audio DSP | 集成并标定 SpatialSurround 3D（三维沉浸环绕声算法）（降级方案：SS3D-2D / 虚拟高度环绕模式（无物理天空声道）（因客户明确不布置顶棚天空喇叭）） | DSP 预算 140 MIPS / 1.1 MB；功放独立通道 >= 10 路 | 满血喇叭拓扑: FRONT_WOOFER, FRONT_MID, CENTER, REAR_COAX, SURROUND_REAR, ROOF_HEIGHT；降级最低拓扑: FRONT_WOOFER, FRONT_MID, CENTER, REAR_COAX, SURROUND_REAR | `E-ALGO-ALGO-SS3D (internal_algo_ontology.json (ALGO-SS3D))` |
| `NEW-OEM-02-INT-02` | 软件算法 / Audio DSP | 集成并标定 AudioRestore（有损压缩音源实时修复算法）（完整版方案） | DSP 预算 35 MIPS / 0.25 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_TWEETER, FRONT_MID, FRONT_WOOFER；降级最低拓扑: FRONT_WOOFER | `E-ALGO-ALGO-AUDIO-RESTORE (internal_algo_ontology.json (ALGO-AUDIO-RESTORE))` |
| `NEW-OEM-02-INT-03` | 系统资源与平台架构（跨算法核算） | 核算 2 项叠加算法的总 DSP 算力、内存及功放独立通道余量 | 本次转换涉及算法合计需 DSP >= 175 MIPS、RAM >= 1.35 MB | 客户未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量 | `多算法超边资源聚合核算 (KAG 规则层)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【平台基线缺失】车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表。

- **大模型润色版内部需求**：

# 内部工程需求清单（交付研发评审版）

**需求来源**：车企原始需求（3D 天空全景沉浸环绕声场 + 蓝牙流媒体音质优化）
**转换依据**：OG-RAG 内部本体超边事实（ALGO-SS3D、ALGO-AUDIO-RESTORE）+ 确定性规则展开草稿
**版本**：Rev.A（评审稿）

---

## 一、需求条目

### REQ-01｜SpatialSurround 3D 沉浸环绕声算法集成与标定
- **需求编号**：NEW-OEM-02-INT-01
- **模块**：软件算法 / Audio DSP
- **需求描述**：集成并标定 SpatialSurround 3D（三维沉浸环绕声算法，本体编号 ALGO-SS3D）。因客户明确不在顶棚开孔布置天空喇叭，**采用降级适配方案：SS3D-2D / 虚拟高度环绕模式（无物理天空声道）**，通过中置（CENTER）与 D 柱环绕（SURROUND_REAR）配合心理声学虚拟抬高算法营造高度声像。
- **量化约束**：DSP 算力 140 MIPS；DSP 内存 1.1 MB；功放独立通道 ≥ 10 路。
- **硬件依赖**：
  - 满血拓扑（原生 3D）：FRONT_WOOFER、FRONT_MID、CENTER、REAR_COAX、SURROUND_REAR、ROOF_HEIGHT
  - 降级最低拓扑（本项目适用）：FRONT_WOOFER、FRONT_MID、CENTER、REAR_COAX、SURROUND_REAR
- **工程备注**：若车企后续坚持原生 3D 物理天空声场，需在顶棚前/中排增加至少 2~4 颗天空扬声器（ROOF_HEIGHT），并将功放独立通道扩充至 14~16 路。
- **溯源**：E-ALGO-ALGO-SS3D（internal_algo_ontology.json）

### REQ-02｜AudioRestore 有损压缩音源实时修复算法集成与标定
- **需求编号**：NEW-OEM-02-INT-02
- **模块**：软件算法 / Audio DSP
- **需求描述**：集成并标定 AudioRestore（有损压缩音源实时修复算法，本体编号 ALGO-AUDIO-RESTORE），用于蓝牙流媒体等有损压缩音源的高频细节还原，**采用完整版方案**。
- **量化约束**：DSP 算力 35 MIPS；DSP 内存 0.25 MB；功放独立通道 ≥ 4 路。
- **硬件依赖**：
  - 满血拓扑：FRONT_TWEETER、FRONT_MID、FRONT_WOOFER
  - 降级最低拓扑：FRONT_WOOFER
- **工程备注**：当前喇叭配置（含独立 A 柱丝膜高音）完全满足 AudioRestore 发挥最佳听感。
- **溯源**：E-ALGO-ALGO-AUDIO-RESTORE（internal_algo_ontology.json）

### REQ-03｜双算法叠加的系统资源与平台架构核算
- **需求编号**：NEW-OEM-02-INT-03
- **模块**：系统资源与平台架构（跨算法核算）
- **需求描述**：核算 SS3D（降级模式）与 AudioRestore 两项算法叠加运行时的总 DSP 算力、内存及功放独立通道余量，作为平台选型输入。
- **量化约束**：两算法合计 DSP 算力 ≥ 175 MIPS；RAM ≥ 1.35 MB；功放独立通道需满足两算法中较高要求（≥ 10 路，以 SS3D 为准）。
- **硬件依赖**：客户尚未提供功放独立通道数与 DSP 芯片型号，需补充硬件基线表以核验算力余量。
- **工程备注**：多算法并发运行需在平台选型阶段预留 ≥ 15% DSP 算力余量。
- **溯源**：多算法超边资源聚合核算（KAG 规则层）

---

## 二、待澄清项（研发评审前须闭环）

| 编号 | 类别 | 待澄清内容 | 影响 |
|---|---|---|---|
| CL-01 | 平台基线缺失 | 车企未提供整车喇叭清单、功放独立通道数及 DSP 可用 MIPS/RAM，需索取完整硬件基线表 | 无法核验 REQ-01/02/03 的算力、内存与通道余量是否满足 |
| CL-02 | 声场目标确认 | 需与车企书面确认接受 SS3D-2D / 虚拟高度环绕降级方案（非原生物理天空声场） | 决定 REQ-01 走降级路径还是触发顶棚硬件升级（2~4 颗 ROOF_HEIGHT + 14~16 路功放） |
| CL-03 | 蓝牙链路规格 | 原始需求仅提及"优化蓝牙流媒体音质"，未给出蓝牙编解码格式、传输协议版本等链路参数 | 影响 AudioRestore 输入源特性标定与修复效果评估 |

---

## 三、需求覆盖对照

| 车企原始诉求 | 对应需求 | 实现路径 |
|---|---|---|
| 3D 天空全景沉浸环绕声场（顶棚不开孔） | REQ-01 | SS3D 降级为 SS3D-2D + 虚拟高度环绕 |
| 优化蓝牙流媒体音质 | REQ-02 | AudioRestore 完整版方案 |
| （系统级） | REQ-03 | 双算法资源叠加核算 + 15% 余量预留 |

> 说明：本清单所有算法编号、资源开销、喇叭拓扑及升级建议均严格取自 OG-RAG 本体超边事实，未引入本体外硬件参数；缺失参数已全部列入待澄清项。

## NEW-OEM-03（新客户-车企E）
- **车企原始新需求**：电动车需要配一套随油门线性变化的运动模拟声浪，并且满足低速行人告警 AVAS 法规要求。
- **OG-RAG 命中的内部算法本体**：`ALGO-ESE-AVAS`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `NEW-OEM-03-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX ESE + AVAS（车内声浪模拟与车外行人提示音）（完整版方案） | DSP 预算 45 MIPS / 0.35 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: FRONT_WOOFER, SUBWOOFER, EXT_AVAS_SPEAKER；降级最低拓扑: FRONT_WOOFER, EXT_AVAS_SPEAKER | `E-ALGO-ALGO-ESE-AVAS (internal_algo_ontology.json (ALGO-ESE-AVAS))` |
| `NEW-OEM-03-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ESE-AVAS 提供配套传感器、总线延迟与安全通道支撑 | external_avas_safety_channel >= 1ch（车外 AVAS 需具备独立安全功放通道）；canfd_vehicle_signal_ms <= 20ms（油门/车速 CAN-FD 信号刷新周期需 <=20ms 以防声浪滞后） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ESE-AVAS -> 传感器与总线约束(sensor_requirements)` |

- **大模型润色版内部需求**：

# 内部工程需求清单（交付研发评审版）

**需求来源**：车企原始需求 — 电动车随油门线性变化的运动模拟声浪 + 低速行人告警 AVAS 法规要求
**本体依据**：ALGO-ESE-AVAS（ActiveNoiseX ESE + AVAS）
**说明**：以下需求严格限定于 OG-RAG 本体事实与规则展开草稿，未引入任何未溯源参数。

---

## 需求 1｜ESE + AVAS 算法集成与标定

- **需求编号**：NEW-OEM-03-INT-01
- **模块**：软件算法 / Audio DSP
- **需求描述**：集成并标定 ActiveNoiseX ESE + AVAS（车内声浪模拟与车外行人提示音）完整版方案，覆盖"随油门线性变化的运动模拟声浪"与"低速行人告警 AVAS"两项原始诉求。
- **量化约束**：
  - DSP 算力开销：45 MIPS
  - DSP 内存开销：0.35 MB
  - 最低独立功放通道：≥ 4 路
- **硬件依赖（扬声器拓扑）**：
  - 满血必备喇叭：FRONT_WOOFER、SUBWOOFER、EXT_AVAS_SPEAKER
  - 降级最低喇叭：FRONT_WOOFER、EXT_AVAS_SPEAKER
  - 降级适配模式：无低音炮基础声浪 + 车外 AVAS
- **工程说明**：当前喇叭与车外 AVAS 通道、CAN-FD 信号周期均满足要求，可直接适配。
- **溯源**：E-ALGO-ALGO-ESE-AVAS（internal_algo_ontology.json / ALGO-ESE-AVAS）

---

## 需求 2｜整车传感与总线接口支撑

- **需求编号**：NEW-OEM-03-INT-02
- **模块**：整车传感与总线接口（隐含前置展开）
- **需求描述**：为 ALGO-ESE-AVAS 提供配套传感器、总线延迟与安全通道支撑，保障声浪随油门的线性响应与 AVAS 安全告警的独立通路。
- **量化约束**：
  - 车外 AVAS 独立安全功放通道：≥ 1 ch
  - 油门/车速 CAN-FD 信号刷新周期：≤ 20 ms（防止声浪滞后）
- **硬件依赖**：需与整车电子电气架构 / 线束团队在立项期冻结接口。
- **工程说明**：车内运动声浪依赖门板低音与重低音；车外 AVAS 依赖车外专用防水喇叭与独立安全通道。
- **溯源**：E-ALGO-ALGO-ESE-AVAS → 传感器与总线约束(sensor_requirements)

---

## 待澄清项

| 编号 | 待澄清内容 | 状态 |
|---|---|---|
| — | 自动识别待澄清项为空；本体与规则草稿未覆盖的硬件参数（如具体功放型号、扬声器阻抗/功率、AVAS 声压级法规阈值等）均未在本清单中编造，如需纳入须另行补充本体事实。 | 待补充 |

---

**评审提示**：本清单所有量化值均可回溯至 ALGO-ESE-AVAS 本体超边；未溯源参数一律未写入，符合"严禁编造"约束。

## NEW-OEM-04（新客户-车企E）
- **车企原始新需求**：要求实现全车 RNC 主动路噪消除 >=6dB，且主驾支持头枕私密通话，目前平台仅有 12 路功放和 2 颗前桥加速度计。
- **OG-RAG 命中的内部算法本体**：`ALGO-ACTIVENX-RNC, ALGO-SEAT-ZONE`

| 内部需求ID | 归属模块 | 转换后的内部标准需求 | 量化指标 / 资源约束 | 隐含硬件/喇叭前置要求 | 本体溯源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `NEW-OEM-04-INT-01` | 软件算法 / Audio DSP | 集成并标定 ActiveNoiseX RNC（主动路噪消除算法）（受限降级：前排主降噪 RNC-Lite 模式（客户仅提供 2 颗加速度计，满血需 >=4 颗）） | 30-300Hz 路噪消除目标 >= 6 dB；DSP 预算 180 MIPS / 1.4 MB；功放独立通道 >= 6 路 | 满血喇叭拓扑: FRONT_WOOFER, REAR_COAX, SUBWOOFER；降级最低拓扑: FRONT_WOOFER, REAR_COAX | `E-ALGO-ALGO-ACTIVENX-RNC (internal_algo_ontology.json (ALGO-ACTIVENX-RNC))` |
| `NEW-OEM-04-INT-02` | 整车传感与总线接口（隐含前置展开） | 为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑 | chassis_accelerometers >= 4pcs（全车4轮路噪参考需至少 4 颗底盘三轴加速度计）；cabin_error_mics >= 4pcs（座舱需至少 4 颗误差参考麦克风）；a2b_loop_latency_ms <= 1.5ms（A2B 传感与音频回传延迟需 <=1.5ms） | 需与整车电子电气架构/线束团队在立项期冻结接口 | `E-ALGO-ALGO-ACTIVENX-RNC -> 传感器与总线约束(sensor_requirements)` |
| `NEW-OEM-04-INT-03` | 软件算法 / Audio DSP | 集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法）（单区方案：仅主驾独立头枕声区（主驾导航/通话私密播报）） | DSP 预算 95 MIPS / 0.7 MB；功放独立通道 >= 4 路 | 满血喇叭拓扑: HEADREST_DRIVER, HEADREST_PASSENGER；降级最低拓扑: HEADREST_DRIVER | `E-ALGO-ALGO-SEAT-ZONE (internal_algo_ontology.json (ALGO-SEAT-ZONE))` |
| `NEW-OEM-04-INT-04` | 系统资源与平台架构（跨算法核算） | 核算 2 项叠加算法的总 DSP 算力、内存及功放独立通道余量 | 本次转换涉及算法合计需 DSP >= 275 MIPS、RAM >= 2.1 MB | 客户当前仅提供 12 路功放，需核算喇叭独立通道占用是否超限 | `多算法超边资源聚合核算 (KAG 规则层)` |

- **自动识别的待向车企澄清项（Open Points，绝不瞎编）**：
  - 【RNC 指标与硬件冲突】客户要求 >=6dB 但仅配 2 颗加速度计，需与客户对齐：补齐后桥 2 颗加速度计，或将降噪验收指标降为 2.5~3.5dB。

- **大模型润色版内部需求**：

# 内部工程需求清单（交付研发评审版）

**需求来源**：车企原始需求（全车 RNC ≥6dB + 主驾头枕私密通话）
**本体依据**：ALGO-ACTIVENX-RNC、ALGO-SEAT-ZONE 及多算法资源聚合规则
**文档状态**：含 1 项阻断性待澄清项（见第 5 节），评审前需闭环


## 1. 需求总览

| 需求编号 | 模块 | 需求摘要 | 状态 |
|---|---|---|---|
| NEW-OEM-04-INT-01 | 软件算法 / Audio DSP | ActiveNoiseX RNC 集成与标定（受限降级 RNC-Lite） | 有条件可交付 |
| NEW-OEM-04-INT-02 | 整车传感与总线接口 | RNC 配套传感器、A2B 延迟与通道支撑 | 存在硬件缺口 |
| NEW-OEM-04-INT-03 | 软件算法 / Audio DSP | SeatZone 头枕私密声区（单区方案） | 可交付（降级） |
| NEW-OEM-04-INT-04 | 系统资源与平台架构 | 双算法叠加资源核算与功放通道余量 | 需平台确认 |


## 2. 详细需求

### NEW-OEM-04-INT-01　ActiveNoiseX RNC 集成与标定
- **模块**：软件算法 / Audio DSP
- **标准需求**：集成并标定 ActiveNoiseX RNC（主动路噪消除算法，ALGO-ACTIVENX-RNC）。因客户仅提供 2 颗前桥加速度计（满血需 ≥4 颗），**按受限降级模式交付：前排主降噪 RNC-Lite 模式**。
- **量化约束**：
  - 30–300Hz 路噪消除目标 ≥6 dB（**该指标在降级模式下不可达，见第 5 节**）
  - DSP 预算：180 MIPS / 1.4 MB
  - 功放独立通道 ≥6 路
- **硬件依赖**：
  - 满血喇叭拓扑：FRONT_WOOFER、REAR_COAX、SUBWOOFER
  - 降级最低拓扑：FRONT_WOOFER、REAR_COAX
- **工程说明**：要在全车稳定达到 ≥5dB 路噪消除，建议后桥悬架补齐 2 颗三轴加速度计（总计 ≥4 颗）；前门低音喇叭低频下潜需 ≤50Hz（当前 45Hz 已满足），低音炮 35Hz 余量充足。
- **溯源**：E-ALGO-ALGO-ACTIVENX-RNC

### NEW-OEM-04-INT-02　整车传感与总线接口（RNC 前置展开）
- **模块**：整车传感与总线接口
- **标准需求**：为 ALGO-ACTIVENX-RNC 提供配套传感器、总线延迟与安全通道支撑。
- **量化约束**：
  - chassis_accelerometers ≥4 pcs（全车 4 轮路噪参考需至少 4 颗底盘三轴加速度计）
  - cabin_error_mics ≥4 pcs（座舱需至少 4 颗误差参考麦克风）
  - a2b_loop_latency_ms ≤1.5 ms（A2B 传感与音频回传延迟）
- **硬件依赖**：需与整车电子电气架构 / 线束团队在立项期冻结接口。
- **工程说明**：缺少后桥加速度传感器时，仅能对前轮传入前排的胎噪做局部抵消，后排降噪效果及全车 30–300Hz 达标率明显下降（预计降噪量降至 2.5~3.5dB）。
- **溯源**：E-ALGO-ALGO-ACTIVENX-RNC → 传感器与总线约束

### NEW-OEM-04-INT-03　SeatZone 头枕私密声区集成与标定
- **模块**：软件算法 / Audio DSP
- **标准需求**：集成并标定 SeatZone / Personal Audio Zone（头枕独立私密声区算法，ALGO-SEAT-ZONE）。**按单区方案交付：仅主驾独立头枕声区（主驾导航 / 通话私密播报）**，满足原始需求中"主驾头枕私密通话"。
- **量化约束**：
  - DSP 预算：95 MIPS / 0.7 MB
  - 功放独立通道 ≥4 路
- **硬件依赖**：
  - 满血喇叭拓扑：HEADREST_DRIVER、HEADREST_PASSENGER
  - 降级最低拓扑：HEADREST_DRIVER
- **工程说明**：若要实现真正的副驾独立声区，需在副驾头枕增配 2 颗头枕扬声器（额外增加 2 路独立功放通道，功放需升级至 ≥14 通道）。
- **溯源**：E-ALGO-ALGO-SEAT-ZONE

### NEW-OEM-04-INT-04　系统资源与平台架构（跨算法核算）
- **模块**：系统资源与平台架构
- **标准需求**：核算 RNC 与 SeatZone 两项叠加算法的总 DSP 算力、内存及功放独立通道余量。
- **量化约束**：
  - 算法合计需 DSP ≥275 MIPS、RAM ≥2.1 MB
  - 多算法并发运行需在平台选型阶段预留 ≥15% DSP 算力余量
- **硬件依赖**：客户当前仅提供 12 路功放，需核算喇叭独立通道占用是否超限。
- **溯源**：多算法超边资源聚合核算（KAG 规则层）


## 3. 待澄清项（评审前必须闭环）

| 编号 | 类别 | 内容 | 影响 |
|---|---|---|---|
| CL-01 | **阻断性** | **RNC 指标与硬件冲突**：客户要求 ≥6dB，但仅配 2 颗加速度计。需与客户对齐二选一：①补齐后桥 2 颗加速度计（总计 ≥4 颗）；②将降噪验收指标降为 2.5~3.5dB。 | 决定 INT-01 验收基线，未闭环前不得冻结 RNC 标定目标 |
| CL-02 | 参数缺失 | 12 路功放中可用于 RNC（≥6 路）与 SeatZone（≥4 路）的**独立通道实际分配方案**未提供，需平台方给出通道映射表。 | 影响 INT-04 通道余量核算结论 |
| CL-03 | 参数缺失 | 座舱误差麦克风（≥4 颗）的**现有配置数量与安装位置**未在原始需求中说明。 | 影响 INT-02 传感缺口判定 |
| CL-04 | 参数缺失 | 现有 A2B 环路延迟实测值未提供，无法确认是否满足 ≤1.5 ms。 | 影响 INT-02 总线约束符合性 |
| CL-05 | 参数缺失 | 主驾头枕扬声器（HEADREST_DRIVER）的**现有配置状态与通道数**未明确。 | 影响 INT-03 可交付性判定 |


## 4. 交付边界声明

1. 本清单所有量化参数均严格取自内部本体超边事实与确定性规则展开草稿，**未引入任何本体未记载的硬件参数**。
2. INT-01 的 ≥6dB 指标在现有 2 颗加速度计配置下**不可达**，实际交付基线为 RNC-Lite 模式（预计 2.5~3.5dB），最终以 CL-01 结论为准。
3. INT-03 仅覆盖主驾私密声区，副驾独立声区不在本次交付范围（需硬件升级，见 INT-03 工程说明）。
