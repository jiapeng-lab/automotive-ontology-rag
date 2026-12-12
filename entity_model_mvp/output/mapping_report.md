# 车企需求 → 内部产品规格 实体映射评审报告（自动生成）

> 本报告由 **零数据库实体映射原型** 基于本地 JSON 实体库确定性生成（自动排除 `deprecated` 旧版本规格）。

## 一、总体统计

- 评审需求总数：**10** 条
- ✅ 完全满足：3 条
- 🟡 条件满足 / 含依赖提醒：4 条
- 🟠 存在硬指标 Gap：3 条
- 🔴 基线不支持：0 条

## 二、总览矩阵

| 需求ID | 来源车企 | 级别 | 归一标准概念 | 命中内部规格 | 判定结论 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `OEM-A-REQ-001` | OEM-德系豪华A | M | CON-AUD-AMP-POWER(多通道D类功放输出能力) | SPEC-AMP-GEN4-001 | 🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH) |
| `OEM-A-REQ-002` | OEM-德系豪华A | M | CON-AUD-AMP-POWER(多通道D类功放输出能力) | SPEC-AMP-GEN4-001 | 🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP) |
| `OEM-A-REQ-003` | OEM-德系豪华A | M | CON-ELEC-CRANKING(12V车规电气与冷启动电压跌落) | SPEC-ELEC-12V-001 | 🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP) |
| `OEM-B-REQ-004` | OEM-新势力B | M | CON-AUD-RNC-ANC(主动路噪与声场降噪（RNC/ANC）) | SPEC-AUD-RNC-003 | 🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH) |
| `OEM-B-REQ-005` | OEM-新势力B | M | CON-AUD-AVAS-SAFETY(安全提示音与AVAS功能安全) | SPEC-AUD-AVAS-004 | 🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH) |
| `OEM-B-REQ-006` | OEM-新势力B | M | CON-DISP-OPTICAL(车载高端显示光学与HDR规格) | SPEC-DISP-NQ7-007 | ✅ 完全满足 (FULL_MATCH) |
| `OEM-B-REQ-007` | OEM-新势力B | O | CON-HUD-AR(AR-HUD视场角与增强现实投影) | SPEC-HUD-RV-008 | 🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH) |
| `OEM-C-REQ-008` | OEM-合资C | M | CON-ENV-THERMAL(车规工作温度与热冲击耐受) | SPEC-ENV-THERM-005 | 🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP) |
| `OEM-C-REQ-009` | OEM-合资C | M | CON-NET-CANFD-SEC(CAN-FD通信、UDS诊断与信息安全) | SPEC-NET-CANFD-006 | ✅ 完全满足 (FULL_MATCH) |
| `OEM-C-REQ-010` | OEM-合资C | O | CON-CDC-UPGRADE(座舱域控模块化可升级与合规预认证) | SPEC-CDC-UPG-001 | ✅ 完全满足 (FULL_MATCH) |

## 三、逐条详细映射与溯源

### OEM-A-REQ-001（OEM-德系豪华A | 强制级别: M）
- **判定结论**：🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH)
- **车企原文**：外置 Class-D 功放需支持至少 8 声道输出，单声道在 14.4V/4Ω 负载下额定功率 >=45W，1kHz/1W 下 THD+N <=0.01%，A计权信噪比 >=100dB。
- **需求溯源**：`OEM_A_Audio_SOR_Demo.xlsx (v2.0, Sheet:Audio / Row 12)`
- **标准概念归一**：CON-AUD-AMP-POWER(多通道D类功放输出能力)
- **命中内部规格**：SPEC-AMP-GEN4-001 | 第四代标准 8 通道 Class-D 车载功放输出规格 (v3.2)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `channels` | >= 8 ch（工况: 4 Ohm 负载） | >= 8 ch（工况: 4 Ohm 负载） | ✅ PASS | 满足：基线能力 8.0 >= 需求下限 8.0。 |
| `power_per_channel` | >= 45 W（工况: 14.4V, 4 Ohm） | >= 45 W（工况: 14.4V, 4 Ohm 额定负载） | ✅ PASS | 满足：基线能力 45.0 >= 需求下限 45.0。 |
| `thd_plus_n` | <= 0.01 %（工况: 1kHz, 1W, 4 Ohm） | <= 0.01 %（工况: 1kHz, 1W, 4 Ohm） | ✅ PASS | 满足：基线能力 0.01 <= 需求上限 0.01。 |
| `snr` | >= 100 dB（工况: A-weighted） | >= 100 dB（工况: A-weighted, 最大输出参考） | ✅ PASS | 满足：基线能力 100.0 >= 需求下限 100.0。 |

- **隐含前置依赖 / 互斥提醒**：
  - 依赖 [SPEC-ELEC-12V-001] 12V 车载电气与启停冷启动压降基线规格（Tier1 12V Automotive Power Baseline）
- **工程/定制评估提示**：
  - [SPEC-AMP-GEN4-001] 标准板为 8ch x 45W；若车企要求 >=12 通道或 >=60W/ch，需切换至 High-Power 平台(双功放芯片+主动散热方案)，BOM 与散热结构需单独报价。
- **内部规格原文溯源**：
  - `SPEC-AMP-GEN4-001: TIER1_AutoAudioSW_AmpGen4_Spec_Demo.xlsx (v3.2, Sheet:Acoustic / Row 14-18)`

### OEM-A-REQ-002（OEM-德系豪华A | 强制级别: M）
- **判定结论**：🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP)
- **车企原文**：面向顶级音响选装包，外置功放需支持 12 声道、单声道功率 >=60W (4Ω)，且信噪比 >=100dB。
- **需求溯源**：`OEM_A_Audio_SOR_Demo.xlsx (v2.0, Sheet:Audio / Row 15)`
- **标准概念归一**：CON-AUD-AMP-POWER(多通道D类功放输出能力)
- **命中内部规格**：SPEC-AMP-GEN4-001 | 第四代标准 8 通道 Class-D 车载功放输出规格 (v3.2)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `channels` | >= 12 ch（工况: 4 Ohm 负载） | >= 8 ch（工况: 4 Ohm 负载） | ⚠️ GAP | 存在 Gap：需求要求 >= 12.0，当前基线仅 8.0（差值 4.0 ch）。 |
| `power_per_channel` | >= 60 W（工况: 14.4V, 4 Ohm） | >= 45 W（工况: 14.4V, 4 Ohm 额定负载） | ⚠️ GAP | 存在 Gap：需求要求 >= 60.0，当前基线仅 45.0（差值 15.0 W）。 |
| `snr` | >= 100 dB（工况: A-weighted） | >= 100 dB（工况: A-weighted, 最大输出参考） | ✅ PASS | 满足：基线能力 100.0 >= 需求下限 100.0。 |

- **隐含前置依赖 / 互斥提醒**：
  - 依赖 [SPEC-ELEC-12V-001] 12V 车载电气与启停冷启动压降基线规格（Tier1 12V Automotive Power Baseline）
- **工程/定制评估提示**：
  - [SPEC-AMP-GEN4-001] 标准板为 8ch x 45W；若车企要求 >=12 通道或 >=60W/ch，需切换至 High-Power 平台(双功放芯片+主动散热方案)，BOM 与散热结构需单独报价。
- **内部规格原文溯源**：
  - `SPEC-AMP-GEN4-001: TIER1_AutoAudioSW_AmpGen4_Spec_Demo.xlsx (v3.2, Sheet:Acoustic / Row 14-18)`

### OEM-A-REQ-003（OEM-德系豪华A | 强制级别: M）
- **判定结论**：🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP)
- **车企原文**：需满足 LV 124 严苛启停电压跌落要求：常态 9V~16V Class A，启停瞬间压降跌至 3.2V 时模块不得重启且能安全恢复。
- **需求溯源**：`OEM_A_Electrical_SOR_Demo.pdf (v2.0, Sec 2.2 Voltage Sag)`
- **标准概念归一**：CON-ELEC-CRANKING(12V车规电气与冷启动电压跌落)
- **命中内部规格**：SPEC-ELEC-12V-001 | 12V 车载电气与启停冷启动压降基线规格 (v3.0)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `operating_voltage` | [9.0, 16.0] V（工况: Class A） | [9.0, 16.0] V（工况: Class A 全性能正常运行） | ✅ PASS | 满足：基线范围 [9.0, 16.0] 完全覆盖需求 [9.0, 16.0]。 |
| `cranking_min_voltage` | <= 3.2 V（工况: LV 124 Start-Stop 严苛压降） | <= 6.0 V（工况: ISO 16750-2 Test A 冷启动压降，Class B 自动静音并在压降恢复后自恢复） | ⚠️ GAP | 存在 Gap：需求要求 <= 3.2，当前基线为 6.0（超出 2.8 V）。 |

- **工程/定制评估提示**：
  - [SPEC-ELEC-12V-001] 标准电源基线支持 6.0V 冷启动自恢复；若车企要求 LV 124 严苛启停 3.2V 压降下不复位，需增加升压电容/Boost 预稳压电路。
- **内部规格原文溯源**：
  - `SPEC-ELEC-12V-001: TIER1_HW_Electrical_Baseline_Demo.xlsx (v3.0, Sheet:ISO16750-2 / Row 4-11)`

### OEM-B-REQ-004（OEM-新势力B | 强制级别: M）
- **判定结论**：🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH)
- **车企原文**：要求具备“静谧座舱降噪 / 路噪主动抵消”功能，粗糙沥青路面 30-300Hz 频段降噪量 >=5dB，算法环路延迟 <=2.0ms。
- **需求溯源**：`OEM_B_Cockpit_RFQ_Demo.docx (v1.3, Sec 4.3 NVH Audio)`
- **标准概念归一**：CON-AUD-RNC-ANC(主动路噪与声场降噪（RNC/ANC）)
- **命中内部规格**：SPEC-AUD-RNC-003 | 软件定义路噪主动消除(RNC)与声场分区算法规格 (v4.0)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `rnc_noise_reduction` | >= 5.0 dB（工况: 30Hz-300Hz 粗糙路面） | >= 6.0 dB（工况: 30Hz-300Hz 典型粗糙路面工况，整车声学标定后） | ✅ PASS | 满足：基线能力 6.0 >= 需求下限 5.0。 |
| `dsp_loop_latency` | <= 2.0 ms（工况: 端到端控制环路） | <= 1.5 ms（工况: 需配合低延迟 A2B 传感器链路） | ✅ PASS | 满足：基线能力 1.5 <= 需求上限 2.0。 |

- **隐含前置依赖 / 互斥提醒**：
  - 依赖 [SPEC-AUD-A2B-002] A2B 同步数字音频总线与 PoC 远程供电规格（Tier1 AutoAudioSW Audio Bus）
- **工程/定制评估提示**：
  - [SPEC-AUD-RNC-003] RNC 降噪指标强依赖车身加速度传感器布置与 A2B 麦克风阵列回传延迟，需包含整车 NVH 联合调音周期。
- **内部规格原文溯源**：
  - `SPEC-AUD-RNC-003: TIER1_AutoAudioSW_RNC_SW_Spec_Demo.pdf (v4.0, Sec 2.3 Performance)`

### OEM-B-REQ-005（OEM-新势力B | 强制级别: M）
- **判定结论**：🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH)
- **车企原文**：低速行人提示音(AVAS)与碰撞预警 Chime 音频链路需达到 ISO 26262 ASIL B 功能安全等级，并支持扬声器开路/短路诊断上报。
- **需求溯源**：`OEM_B_Cockpit_RFQ_Demo.docx (v1.3, Sec 6.1 Safety Audio)`
- **标准概念归一**：CON-AUD-AVAS-SAFETY(安全提示音与AVAS功能安全)
- **命中内部规格**：SPEC-AUD-AVAS-004 | ISO 26262 ASIL B 级安全提示音与 AVAS 通路规格 (v2.1)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `asil_level` | ASIL B（工况: AVAS与安全提示音通路） | QM/ASIL A/ASIL B（工况: 独立安全音频监控通路 + 外部扬声器负载诊断） | ✅ PASS | 满足：基线支持 ASIL B。 |
| `load_diagnostics` | 支持（工况: 通过车内总线实时上报故障） | 支持（工况: 开路/对地短路/对电源短路/负载间短路经 CAN-FD 上报） | ✅ PASS | 满足：基线能力匹配。 |

- **隐含前置依赖 / 互斥提醒**：
  - 依赖 [SPEC-NET-CANFD-006] CAN-FD 5Mbps、UDS 诊断与 HSM/SecOC 安全通信规格（Tier1 Classic/Adaptive AUTOSAR Stack）
- **工程/定制评估提示**：
  - [SPEC-AUD-AVAS-004] 仅独立安全提示音/AVAS 通路达到 ASIL B；娱乐主音频通路维持 QM 等级。
- **内部规格原文溯源**：
  - `SPEC-AUD-AVAS-004: TIER1_Safety_Audio_Architecture_Demo.pdf (v2.1, Sec 5.2 Functional Safety)`

### OEM-B-REQ-006（OEM-新势力B | 强制级别: M）
- **判定结论**：✅ 完全满足 (FULL_MATCH)
- **车企原文**：旗舰中控屏需通过 HDR10+ 认证，峰值亮度 >=1000 nits，并具备触觉反馈功能。
- **需求溯源**：`OEM_B_Display_RFQ_Demo.xlsx (v1.3, Sheet:HMI / Row 8)`
- **标准概念归一**：CON-DISP-OPTICAL(车载高端显示光学与HDR规格)
- **命中内部规格**：SPEC-DISP-NQ7-007 | AutoDisplay NQ7 旗舰车载 HDR10+ 显示规格 (v2.0)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `hdr_certification` | HDR10+（工况: 车规量产认证） | HDR10/HDR10+（工况: 业界首批 HDR10+ 车规认证 + 无镉量子点膜(RoHS)） | ✅ PASS | 满足：基线支持 HDR10+。 |
| `peak_brightness` | >= 1000 nits（工况: 局域调光峰值） | >= 1200 nits（工况: 局域调光(Local Dimming)防光晕设计） | ✅ PASS | 满足：基线能力 1200.0 >= 需求下限 1000.0。 |
| `solenoid_haptics` | 支持（工况: 主驾盲操触觉反馈） | 支持（工况: 支持可定制电磁触觉反馈） | ✅ PASS | 满足：基线能力匹配。 |

- **内部规格原文溯源**：
  - `SPEC-DISP-NQ7-007: TIER1_AutoDisplay_NQ3_NQ5_NQ7_Public_Demo.pdf (v2.0, Sec 2.2 NQ7 Tier)`

### OEM-B-REQ-007（OEM-新势力B | 强制级别: O）
- **判定结论**：🟡 条件满足 / 含前置依赖 (CONDITIONAL_MATCH)
- **车企原文**：AR-HUD 需支持至少 14° 水平视场角与 4.5° 垂直视场角，适配无楔形膜前风挡，且戴偏光太阳镜时清晰可见。
- **需求溯源**：`OEM_B_Display_RFQ_Demo.xlsx (v1.3, Sheet:HUD / Row 3)`
- **标准概念归一**：CON-HUD-AR(AR-HUD视场角与增强现实投影)
- **命中内部规格**：SPEC-HUD-RV-008 | AutoVision AR-HUD 大视场角与三维融合投影规格 (v2.3)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `fov_horizontal` | >= 14.0 deg（工况: 无楔形膜风挡） | >= 15.0 deg（工况: Extra-Large 型号支持 15° x 5°（Large 型号为 12° x 4°）） | ✅ PASS | 满足：基线能力 15.0 >= 需求下限 14.0。 |
| `fov_vertical` | >= 4.5 deg（工况: 无楔形膜风挡） | >= 5.0 deg（工况: Extra-Large 型号，兼容无楔形膜前风挡） | ✅ PASS | 满足：基线能力 5.0 >= 需求下限 4.5。 |
| `polarized_sunglasses_visible` | 支持（工况: 强光+偏光太阳镜） | 支持（工况: 强光及佩戴偏光太阳镜工况下清晰可视） | ✅ PASS | 满足：基线能力匹配。 |

- **隐含前置依赖 / 互斥提醒**：
  - 依赖 [SPEC-CDC-UPG-001] AutoCDC 座舱域控 SiP 模块化升级与预认证规格（AutoCDC Cockpit Domain Controller）
- **工程/定制评估提示**：
  - [SPEC-HUD-RV-008] 15° x 5° 为 Extra-Large 型号规格，需核对前舱仪表台封装体积空间。
- **内部规格原文溯源**：
  - `SPEC-HUD-RV-008: TIER1_AutoVision_Public_Spec_Demo.pdf (v2.3, Sec 3.1 AR-HUD)`

### OEM-C-REQ-008（OEM-合资C | 强制级别: M）
- **判定结论**：🟠 部分满足 / 存在硬指标 Gap (PARTIAL_GAP)
- **车企原文**：功放布置于后备箱密闭备胎槽旁，要求连续工作温度范围满足 -40°C 至 +105°C（依据 ISO 16750-4）。
- **需求溯源**：`OEM_C_Env_SOR_Demo.pdf (v1.0, Sec 3.2 Thermal)`
- **标准概念归一**：CON-ENV-THERMAL(车规工作温度与热冲击耐受)
- **命中内部规格**：SPEC-ENV-THERM-005 | 座舱内安装模块车规高低温环境基线规格 (v2.4)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `operating_temp` | [-40, 105] C（工况: 后备箱密闭安装位） | [-40, 85] C（工况: 乘员舱内自然对流安装位） | ⚠️ GAP | 存在 Gap：上限不足（需 105.0，基线 85.0）。 |

- **工程/定制评估提示**：
  - [SPEC-ENV-THERM-005] 标准座舱件上限为 +85°C；若布置于密闭后备箱或高热耗区要求 +105°C 连续工作，需升级 AEC-Q100 Grade 2 器件与压铸散热壳体。
- **内部规格原文溯源**：
  - `SPEC-ENV-THERM-005: TIER1_HW_Env_Baseline_Demo.pdf (v2.4, Sec 3.1 Climatic)`

### OEM-C-REQ-009（OEM-合资C | 强制级别: M）
- **判定结论**：✅ 完全满足 (FULL_MATCH)
- **车企原文**：车内控制通信采用 CAN-FD（数据段 5Mbps），需支持 ISO 14229 UDS 诊断及 HSM/SecOC 报文认证。
- **需求溯源**：`OEM_C_Network_SOR_Demo.pdf (v1.0, Sec 5.1 CAN-FD)`
- **标准概念归一**：CON-NET-CANFD-SEC(CAN-FD通信、UDS诊断与信息安全)
- **命中内部规格**：SPEC-NET-CANFD-006 | CAN-FD 5Mbps、UDS 诊断与 HSM/SecOC 安全通信规格 (v4.4)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `canfd_data_rate` | >= 5.0 Mbps（工况: CAN-FD 数据段） | >= 5.0 Mbps（工况: 仲裁段 500kbps / 数据段最高 5Mbps） | ✅ PASS | 满足：基线能力 5.0 >= 需求下限 5.0。 |
| `uds_diagnostics` | 支持（工况: ISO 14229） | 支持（工况: 完整支持 ISO 14229 UDS 诊断服务与 AUTOSAR NM） | ✅ PASS | 满足：基线能力匹配。 |
| `secoc_hsm` | 支持（工况: 安全启动 + SecOC） | 支持（工况: 集成 HSM 安全启动、FOTA 加密及 CAN-FD SecOC 报文认证） | ✅ PASS | 满足：基线能力匹配。 |

- **内部规格原文溯源**：
  - `SPEC-NET-CANFD-006: TIER1_SW_Network_Sec_Spec_Demo.pdf (v4.4, Sec 5.1-5.3)`

### OEM-C-REQ-010（OEM-合资C | 强制级别: O）
- **判定结论**：✅ 完全满足 (FULL_MATCH)
- **车企原文**：座舱域控需支持软件 12 个月内快速迭代，硬件具备模块化升级能力，并提前完成蓝牙/Wi-Fi 预认证以缩短出海周期。
- **需求溯源**：`OEM_C_CDC_SOR_Demo.pdf (v1.0, Sec 1.4 Lifecycle)`
- **标准概念归一**：CON-CDC-UPGRADE(座舱域控模块化可升级与合规预认证)
- **命中内部规格**：SPEC-CDC-UPG-001 | AutoCDC 座舱域控 SiP 模块化升级与预认证规格 (v3.1)

| 指标项 | 车企要求 | 内部规格基线 | 核验 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| `sw_upgrade_cycle` | <= 12 months（工况: 量产后持续迭代） | <= 12 months（工况: 支持 3-12 个月周期持续软件功能迭代） | ✅ PASS | 满足：基线能力 12.0 <= 需求上限 12.0。 |
| `hw_sip_upgrade` | 支持（工况: 不改主架构实现硬件升级） | 支持（工况: 支持约 24 个月周期的通用封装 SiP 硬件模块换代） | ✅ PASS | 满足：基线能力匹配。 |
| `bt_wifi_precertified` | 支持（工况: 全球主要市场型式预认证） | 支持（工况: 内置主要市场蓝牙/Wi-Fi 型式预认证） | ✅ PASS | 满足：基线能力匹配。 |

- **内部规格原文溯源**：
  - `SPEC-CDC-UPG-001: TIER1_AutoCDC_Public_Spec_Demo.pdf (v3.1, Sec 1.1 Architecture)`
