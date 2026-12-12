"""
V0.1 实体模型定义（零外部依赖，纯 Python 标准库 dataclasses）
用于「车企需求 (OEM SOR/RFQ) -> 内部产品规格 (Internal Spec)」精准映射转换。
后续如需强运行时校验或对接 LLM Structured Output，可直接无缝替换为 Pydantic v2 BaseModel。
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Literal, Optional


OperatorType = Literal[">=", "<=", "range", "enum", "boolean"]
PriorityType = Literal["M", "O", "I"]  # Mandatory / Optional / Informational
SpecStatusType = Literal["active", "deprecated", "draft"]
MatchStatusType = Literal[
    "FULL_MATCH",         # 完全满足
    "CONDITIONAL_MATCH",  # 条件满足（存在工况差异或显式前置依赖需确认）
    "PARTIAL_GAP",        # 部分满足（存在硬性数值/能力差距，需评估定制）
    "NOT_SUPPORTED",      # 当前基线不支持
]


@dataclass
class CanonicalConcept:
    """中间标准概念层：消除不同车企黑话与术语差异的桥梁"""
    concept_id: str
    standard_name: str
    domain: str
    description: str
    oem_aliases: list[str] = field(default_factory=list)
    standard_unit: Optional[str] = None


@dataclass
class MetricConstraint:
    """指标与工况实体：将数值/阈值与前置工况条件强绑定，防止切块丢失边界"""
    metric_name: str
    operator: OperatorType
    value: Any  # float/int, [min, max], str, list[str], or bool
    unit: Optional[str] = None
    condition: Optional[str] = None      # 触发/测试工况（电压、温度、频段、负载等）
    standard_ref: Optional[str] = None   # 关联行业/车规标准（ISO 16750-2, LV 124 等）


@dataclass
class SourceRef:
    """原文溯源锚点"""
    document: str
    version: str
    location: str  # 章节号 / Sheet+行号 / 页码


@dataclass
class OEMRequirement:
    """需求侧实体（相当于 OG-RAG 需求侧超边）"""
    req_id: str
    oem: str
    project: str
    priority: PriorityType
    raw_text: str
    source_ref: SourceRef
    mapped_concepts: list[str] = field(default_factory=list)  # 可留空由映射引擎自动归一
    constraints: list[MetricConstraint] = field(default_factory=list)


@dataclass
class InternalSpec:
    """供给侧实体（相当于 OG-RAG 内部规格超边 + Graphiti 版本状态）"""
    spec_id: str
    product_line: str
    platform: str
    module: str
    title: str
    version: str
    status: SpecStatusType
    valid_from: str
    implements_concepts: list[str]
    capabilities: list[MetricConstraint]
    source_ref: SourceRef
    valid_to: Optional[str] = None
    depends_on: list[str] = field(default_factory=list)
    conflicts_with: list[str] = field(default_factory=list)
    customization_note: Optional[str] = None


@dataclass
class ConstraintCheckResult:
    """单条指标/工况的确定性规则核验结果"""
    metric_name: str
    req_expr: str
    spec_expr: str
    passed: bool
    status: Literal["PASS", "CONDITIONAL", "GAP", "MISSING_IN_SPEC"]
    detail: str


@dataclass
class MappingReportItem:
    """最终结构化输出（可直接转 Markdown 评审报告或 Excel Compliance Matrix）"""
    req_id: str
    oem: str
    priority: PriorityType
    raw_text: str
    normalized_concepts: list[str]
    matched_spec_ids: list[str]
    matched_spec_titles: list[str]
    match_status: MatchStatusType
    constraint_checks: list[ConstraintCheckResult]
    dependency_alerts: list[str]
    customization_hints: list[str]
    spec_sources: list[str]
    req_source: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
