# 端到端 DeepSeek 回答质量对照（传统切分 RAG vs OG-RAG 本体超图）

> 同一个大模型（`deepseek-chat`）、同一道车企复合需求题、相同 Top-5 召回上限，仅替换喂给大模型的检索上下文。

## T3-01（Tier3_双诉求复合需求）
**测试需求**：车企同时要求高速低频路噪消除(RNC)以及主副驾互不打扰私密声区，各自对应的内部算法、DSP算力和必备硬件是什么？

### A. 传统固定切分 RAG + DeepSeek 的回答
**1. 高速低频路噪消除（RNC）**

- **内部算法编号**：ALGO-ACTIVENX-RNC（ActiveNoiseX RNC，主动路噪消除）。车企非标叫法（主动路噪消除/RNC/胎噪抵消/路面轰鸣消除/低频路噪降噪）需在立项评审时统一映射至该编号。
- **DSP算力**：180 MIPS；DSP内存 1.4 MB。
- **必备硬件**：最低独立功放通道 6 路；传感器与总线约束为 cabin_error_mics >= 2pcs、canfd_rpm_signal <= 10ms，即需通过 CAN-FD 实时获取发动机/增程器 RPM 转速信号（周期 <=10ms）并配备 >=2 颗座舱误差麦。
- **交付/集成要点**：交付含静态台架白盒验证、半消声室声学传递函数采集、实车多工况主观盲听评审、量产下线 EOL 参数校验；多算法并发时需在软件集成前完成 DSP 周期负载分析、DMA 缓冲对齐及异常静音保护测试，确保无爆音（Pop/Click）及看门狗复位风险。

**2. 主副驾互不打扰私密声区**

- **内部算法编号**：ALGO-SEAT-ZONE（SeatZone，头枕独立私密声区）。车企非标叫法（独立私密声区/双区独立听音/主副驾互不打扰/头枕导航播报/Personal Audio Zone）需统一映射至该编号。
- **DSP算力**：上下文未提供/缺失（该条目片段未给出 DSP 算力与内存数值）。
- **必备硬件**：实现主副驾双区需副驾增配 2 颗独立通道头枕喇叭（共占 4 路功放），整车功放建议 >=14 通道；若副驾未配头枕喇叭（HEADREST_PASSENGER），则降级为仅主驾独立头枕声区。传感器与总线约束：无额外传感器要求。
- **交付/集成要点**：交付含静态台架白盒验证、半消声室声学标定等流程（片段在此处截断，后续步骤上下文未提供/缺失）；需与整车 NVH、座舱域控及线束团队同步接口定义。

**3. 两算法并发的工程提示**

- 上下文明确：多算法并发运行需由系统架构师在软件集成前完成 DSP 周期负载分析、DMA 缓冲对齐及异常静音保护测试。两算法合计算力是否满足平台预算，需结合车型平台 DSP 总算力核验；本问题所涉片段未给出 SEAT-ZONE 算力，**合计负载无法据此计算（上下文未提供/缺失）**。
- 参考车型平台 PLAT-FLAGSHIP 具备 900 MIPS 双核 DSP、20 路功放、主副驾双头枕、6 颗误差麦，可作为适配核验基线；但该平台是否满足上述两算法并发的具体资源预算，上下文未提供明确结论。

### B. OG-RAG 本体超图 + DeepSeek 的回答（命中超边：`['ALGO-SEAT-ZONE', 'ALGO-ACTIVENX-RNC', 'ALGO-SS3D']`）
以下按【参考上下文】逐项给出内部工程要点；上下文未覆盖的字段明确标注缺失。

## 1. 高速低频路噪消除（RNC）
- **内部算法编号/标准名**：ALGO-ACTIVENX-RNC / ActiveNoiseX RNC（主动路噪消除）
- **DSP算力**：180 MIPS
- **DSP内存**：1.4 MB
- **最低功放通道**：6 路
- **满血必备喇叭**：FRONT_WOOFER、REAR_COAX、SUBWOOFER
- **降级最低喇叭**：FRONT_WOOFER、REAR_COAX
- **降级模式**：RNC-Lite 前排局部路噪抵消
- **降级原因（工程约束）**：后桥缺少加速度计或无低音炮时，后排降噪衰减明显，全车 30–300Hz 降噪量由 >=5dB 降至 2.5~3.5dB
- **传感与总线约束**：chassis_accelerometers>=4pcs、cabin_error_mics>=4pcs、a2b_loop_latency<=1.5ms
- **升级建议（达成全车>=5dB）**：前后桥共>=4颗底盘三轴加速度计、座舱>=4颗误差麦、A2B延迟<=1.5ms、前门低音下潜<=50Hz

## 2. 主副驾互不打扰私密声区
- **内部算法编号/标准名**：ALGO-SEAT-ZONE / SeatZone（头枕独立私密声区）
- **DSP算力**：95 MIPS
- **DSP内存**：0.7 MB
- **最低功放通道**：4 路
- **满血必备喇叭**：HEADREST_DRIVER、HEADREST_PASSENGER
- **降级最低喇叭**：HEADREST_DRIVER
- **降级模式**：仅主驾独立头枕声区
- **降级原因（工程约束）**：副驾未配头枕喇叭（HEADREST_PASSENGER）时无法做双区隔离，仅支持主驾私密导航/电话
- **传感与总线约束**：无额外传感器要求
- **升级建议（实现主副驾双区）**：副驾增配2颗独立通道头枕喇叭（共占4路功放），整车功放建议>=14通道

## 3. 同时搭载时的合并工程要点（仅基于上述两条超边可推导）
- **DSP算力合计下限（简单相加）**：180 + 95 = 275 MIPS
- **DSP内存合计下限（简单相加）**：1.4 + 0.7 = 2.1 MB
- **功放通道约束**：RNC 最低 6 路；SeatZone 最低 4 路；SeatZone 双区升级建议整车功放>=14通道。两者共用同一功放时的“合并最低通道数/合并满血通道数”上下文未提供，缺失。
- **必备硬件合并清单（满血）**：FRONT_WOOFER、REAR_COAX、SUBWOOFER、HEADREST_DRIVER、HEADREST_PASSENGER；传感侧需 chassis_accelerometers>=4pcs、cabin_error_mics>=4pcs、a2b_loop_latency<=1.5ms。
- **两算法之间的资源冲突/共享约束（如是否可共用误差麦、头枕喇叭是否参与RNC、联合降级策略）**：上下文未提供/缺失。

---

## T4-01（Tier4_三诉求高密度复合）
**测试需求**：新车型同时提出：胎噪主动路噪消除、主副驾独立私密声区、以及运动模拟声浪+AVAS，需要映射哪3个算法及各自MIPS算力？

### A. 传统固定切分 RAG + DeepSeek 的回答
**映射的3个算法及MIPS算力：**

1. **胎噪主动路噪消除** → 映射至 **ALGO-ACTIVENX-RNC**（ActiveNoiseX RNC，主动路噪消除）
   - DSP算力：**180 MIPS**（上下文明确给出）

2. **主副驾独立私密声区** → 映射至 **ALGO-SEAT-ZONE**（SeatZone，头枕独立私密声区）
   - DSP算力：**上下文未提供/缺失**（参考上下文中该条目未给出MIPS数值）

3. **运动模拟声浪+AVAS** → 映射至 **ALGO-ESE-AVAS**（ActiveNoiseX ESE+AVAS，车内声浪模拟与车外行人警示）
   - DSP算力：**上下文未提供/缺失**（参考上下文中该条目未给出MIPS数值）

**补充说明（仅基于上下文）：**
- 三个条目均属Tier-1 AutoAudioSW 软件定义声学能力包，立项评审时需先将车企非标术语统一映射至上述条目编号，并与整车 NVH、座舱域控及线束团队同步接口定义。
- 仅 ALGO-ACTIVENX-RNC 在上下文中明确给出 DSP 算力 180 MIPS、DSP内存 1.4 MB、最低独立功放通道 6 路；其余两个算法的算力/内存/通道预算在参考上下文中未提供，需另行补充确认。

### B. OG-RAG 本体超图 + DeepSeek 的回答（命中超边：`['ALGO-ACTIVENX-RNC', 'ALGO-SEAT-ZONE', 'ALGO-ESE-AVAS']`）
需要映射以下3个算法，各自DSP算力如下：

1. **ALGO-ACTIVENX-RNC（ActiveNoiseX RNC，主动路噪消除）**  
   - DSP算力：**180 MIPS**

2. **ALGO-SEAT-ZONE（SeatZone，头枕独立私密声区）**  
   - DSP算力：**95 MIPS**

3. **ALGO-ESE-AVAS（ActiveNoiseX ESE+AVAS，车内声浪模拟与车外行人警示）**  
   - DSP算力：**45 MIPS**

以上均来自参考上下文；三项合计算力上下文未提供，需另行汇总确认。

---

## T5-02（Tier5_跨表车型平台适配）
**测试需求**：中高端SUV-M2(PLAT-MID)想上杜比全景声Dolby Atmos，它的功放通道数、DSP算力和喇叭配置离满血Atmos差在哪？

### A. 传统固定切分 RAG + DeepSeek 的回答
以下严格按参考上下文对比 **PLAT-MID（中高端SUV-M2）** 与 **ALGO-DOLBY-ATMOS 满血 7.1.4** 的工程差距，未提供项明确标注缺失。

## 1. 功放通道数
- PLAT-MID 基线：座舱独立功放通道 **12 路**（另有车外 AVAS 安全通道 1 路）。
- 满血 Atmos 要求：**≥16 路独立功放通道**。
- 差距：**少 4 路**（12 → ≥16）。

## 2. DSP 算力与内存
- PLAT-MID 基线：DSP 可用算力 **450 MIPS**，可用内存 **3.5 MB**。
- 满血 Atmos 要求：**≥260 MIPS / 2.4 MB 专属 DSP 资源**。
- 差距：**算力与内存均满足满血要求**（450 ≥ 260 MIPS，3.5 ≥ 2.4 MB）。注意上下文表述为“专属 DSP 资源”，PLAT-MID 的 450 MIPS / 3.5 MB 是否为“专属”分配，**上下文未提供/缺失**。

## 3. 喇叭配置
- PLAT-MID 已配置角色：FRONT_WOOFER、FRONT_MID、FRONT_TWEETER、CENTER、REAR_COAX、SURROUND_REAR、HEADREST_DRIVER、SUBWOOFER、EXT_AVAS_SPEAKER；整车 **15 颗**。
- 满血 7.1.4 要求：**4 颗顶棚天空喇叭（ROOF_HEIGHT）**，且需具备独立重低音（SUBWOOFER）。
- 差距：
  - **缺 ROOF_HEIGHT 天空喇叭**：PLAT-MID 明确“缺顶棚天空喇叭(ROOF_HEIGHT)”，满血需 4 颗，差距 **4 颗**。
  - **SUBWOOFER**：PLAT-MID 已配置，满足。
  - **副驾头枕**：PLAT-MID 缺 HEADREST_PASSENGER；满血 7.1.4 是否强制要求副驾头枕，**上下文未提供/缺失**。

## 4. 认证与降级路径
- 杜比官方车规认证强制要求至少 **2 颗物理顶棚天空声道（ROOF_HEIGHT）** 及独立重低音（SUBWOOFER）；缺天空声道无法通过 Atmos 认证。
- 造型/BOM/安装空间受限时，可切换至 **5.1.2 精简版杜比全景声认证配置**（降级适配模式）。
- PLAT-MID 当前缺 ROOF_HEIGHT，因此**无法直接通过满血 Atmos 认证**；若要上 Atmos，需增加天空声道（满血 4 颗，或至少满足认证下限 2 颗）并补齐功放通道，或走 5.1.2 降级认证路径。

## 5. 其他相关约束（上下文提及）
- A2B 端到端音频延迟需 **≤2.0 ms**；PLAT-MID 基线 A2B 延迟 **1.2 ms**，满足。
- 满血 7.1.4 需走杜比实验室认证。
- 多算法并发运行时的资源分配规则，**上下文未提供/缺失**。

## 结论（工程要点）
PLAT-MID 上满血 Dolby Atmos 的主要差距是：**功放通道 12 路不足（需 ≥16 路）**、**缺 4 颗 ROOF_HEIGHT 天空喇叭**；DSP 算力/内存数值上满足满血门槛，但“专属资源”是否达标上下文未提供。若不改硬件，只能考虑 **5.1.2 精简版 Atmos 认证配置**，且仍需满足至少 2 颗天空声道与独立重低音的认证强制要求。

### B. OG-RAG 本体超图 + DeepSeek 的回答（命中超边：`['ALGO-DOLBY-ATMOS', 'ALGO-SEAT-ZONE', 'ALGO-SS3D']`）
以下仅依据提供的上下文整理，**未提供的整车平台信息（如 PLAT-MID 当前实际功放通道数、DSP 资源、喇叭清单）上下文未提供/缺失**，因此无法做“差值”计算；只能给出满血 Dolby Atmos 的内部工程门槛与缺口判定要点。

## 1. 满血 Dolby Atmos 工程门槛（ALGO-DOLBY-ATMOS）
- **功放通道数**：最低 **16 路**（min_amp_channels）
- **DSP 算力**：**260 MIPS**
- **DSP 内存**：**2.4 MB**
- **满血必备喇叭（required_full）**：
  - FRONT_WOOFER
  - FRONT_MID
  - FRONT_TWEETER
  - CENTER
  - REAR_COAX
  - SURROUND_REAR
  - ROOF_HEIGHT
  - SUBWOOFER
- **升级建议（满血 7.1.4）**：
  - ≥16 路独立功放通道
  - **4 颗顶棚天空喇叭（ROOF_HEIGHT）**
  - ≥260 MIPS / 2.4 MB 专属 DSP 资源
  - 需走杜比实验室认证
- **总线约束**：a2b_loop_latency ≤ 2.0 ms

## 2. 降级配置门槛（用于判断“离满血差在哪”）
- **降级最低喇叭（required_degraded）**：
  - FRONT_WOOFER
  - CENTER
  - REAR_COAX
  - SURROUND_REAR
  - ROOF_HEIGHT
  - SUBWOOFER
- **降级模式**：5.1.2 精简版杜比全景声认证配置
- **降级原因**：杜比官方车规认证强制要求至少 **2 颗物理顶棚天空声道（ROOF_HEIGHT）** 及 **独立重低音（SUBWOOFER）**；缺天空声道无法通过 Atmos 认证。

## 3. 针对 PLAT-MID 的缺口判定要点（需先补齐平台现状）
请先提供/确认 PLAT-MID 的以下现状，才能形成“差值清单”：
1. 当前功放独立通道数是否 ≥16 路；
2. 当前 DSP 是否具备 ≥260 MIPS 与 ≥2.4 MB 专属资源；
3. 喇叭清单是否包含满血 8 类喇叭，尤其是：
   - ROOF_HEIGHT 数量是否达到满血建议的 **4 颗**；
   - 是否具备独立 **SUBWOOFER**；
   - 是否具备 **FRONT_TWEETER**（满血必备，降级清单未列）。
4. A2B 环路延迟是否满足 ≤2.0 ms。

**结论**：上下文未提供 PLAT-MID 当前配置，无法给出具体“差几路、差多少 MIPS/MB、差哪几颗喇叭”的数值结论；只能明确满血 Atmos 的硬门槛为 **16 路功放、260 MIPS、2.4 MB、8 类必备喇叭（含 4 颗 ROOF_HEIGHT 与 SUBWOOFER）、A2B ≤2.0 ms，并通过杜比认证**。

---
