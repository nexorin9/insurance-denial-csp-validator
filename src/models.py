"""规则数据模型定义

包含所有医保拒付规则的实体类：
- DenialRule: 拒付规则基类
- MutualExclusionRule: 互斥规则（药品A+诊断B不可同时）
- IndicationRule: 适应症规则（药品A仅限于诊断X且需满足某检查结果）
- DurationRule: 疗程规则（药品A使用天数>N需额外审批）
- DosageRule: 剂量规则（单次剂量上限）
- QuantityLimitRule: 数量上限规则（单次/累计数量上限）
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class RuleType(Enum):
    """规则类型枚举"""
    MUTUAL_EXCLUSION = "mutual_exclusion"
    INDICATION = "indication"
    DURATION = "duration"
    DOSAGE = "dosage"
    QUANTITY_LIMIT = "quantity_limit"


class Severity(Enum):
    """严重程度枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class DenialRule:
    """拒付规则基类"""
    rule_id: str
    rule_type: Optional[RuleType] = None
    description: str = ""
    severity: Severity = Severity.MEDIUM
    effective_date: str = ""
    remark: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "rule_id": self.rule_id,
            "rule_type": self.rule_type.value,
            "description": self.description,
            "severity": self.severity.value,
            "effective_date": self.effective_date,
            "remark": self.remark
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DenialRule":
        """从字典创建"""
        rule_type = RuleType(data["rule_type"])
        severity = Severity(data["severity"])

        # 根据 rule_type 返回对应子类
        if rule_type == RuleType.MUTUAL_EXCLUSION:
            return MutualExclusionRule.from_dict(data)
        elif rule_type == RuleType.INDICATION:
            return IndicationRule.from_dict(data)
        elif rule_type == RuleType.DURATION:
            return DurationRule.from_dict(data)
        elif rule_type == RuleType.DOSAGE:
            return DosageRule.from_dict(data)
        elif rule_type == RuleType.QUANTITY_LIMIT:
            return QuantityLimitRule.from_dict(data)
        else:
            raise ValueError(f"Unknown rule type: {rule_type}")


@dataclass
class MutualExclusionRule(DenialRule):
    """互斥规则：药品A+诊断B不可同时出现

    例如：重组人血小板生成素注射液 + 血栓性血小板减少性紫癜 不可同时使用
    """
    drug_codes: List[str] = field(default_factory=list)      # 互斥药品编码列表
    diagnosis_codes: List[str] = field(default_factory=list)  # 互斥诊断编码列表
    reason: Optional[str] = None  # 互斥原因说明

    def __post_init__(self):
        self.rule_type = RuleType.MUTUAL_EXCLUSION

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "drug_codes": self.drug_codes,
            "diagnosis_codes": self.diagnosis_codes,
            "reason": self.reason
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MutualExclusionRule":
        return cls(
            rule_id=data["rule_id"],
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description=data["description"],
            severity=Severity(data["severity"]),
            effective_date=data["effective_date"],
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            diagnosis_codes=data.get("diagnosis_codes", []),
            reason=data.get("reason")
        )


@dataclass
class IndicationRule(DenialRule):
    """适应症规则：药品A仅限于诊断X且需满足某检查结果

    例如：某抗菌药物仅限于敏感菌感染，且需有病原学检查结果
    """
    drug_codes: List[str] = field(default_factory=list)        # 药品编码列表
    allowed_diagnosis_codes: List[str] = field(default_factory=list)  # 允许的诊断编码
    required_test_results: List[str] = field(default_factory=list)   # 必需的检查结果条件
    reason: Optional[str] = None  # 限制原因说明

    def __post_init__(self):
        self.rule_type = RuleType.INDICATION

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "drug_codes": self.drug_codes,
            "allowed_diagnosis_codes": self.allowed_diagnosis_codes,
            "required_test_results": self.required_test_results,
            "reason": self.reason
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IndicationRule":
        return cls(
            rule_id=data["rule_id"],
            rule_type=RuleType.INDICATION,
            description=data["description"],
            severity=Severity(data["severity"]),
            effective_date=data["effective_date"],
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            allowed_diagnosis_codes=data.get("allowed_diagnosis_codes", []),
            required_test_results=data.get("required_test_results", []),
            reason=data.get("reason")
        )


@dataclass
class DurationRule(DenialRule):
    """疗程规则：药品A使用天数>N需额外审批

    例如：某镇痛药连续使用超过7天需额外审批
    """
    drug_codes: List[str] = field(default_factory=list)  # 药品编码列表
    max_days: int = 0                     # 最大允许天数
    cumulative: bool = False               # True=累计天数计算, False=连续天数计算
    require_approval: bool = True         # 超疗程是否需审批
    approval_dept: Optional[str] = None   # 审批科室
    reason: Optional[str] = None  # 限制原因说明

    def __post_init__(self):
        self.rule_type = RuleType.DURATION

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "drug_codes": self.drug_codes,
            "max_days": self.max_days,
            "cumulative": self.cumulative,
            "require_approval": self.require_approval,
            "approval_dept": self.approval_dept,
            "reason": self.reason
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DurationRule":
        return cls(
            rule_id=data["rule_id"],
            rule_type=RuleType.DURATION,
            description=data["description"],
            severity=Severity(data["severity"]),
            effective_date=data["effective_date"],
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_days=data.get("max_days", 0),
            cumulative=data.get("cumulative", False),
            require_approval=data.get("require_approval", True),
            approval_dept=data.get("approval_dept"),
            reason=data.get("reason")
        )


@dataclass
class DosageRule(DenialRule):
    """剂量规则：单次剂量上限

    例如：某药品单次剂量不得超过XXmg
    """
    drug_codes: List[str] = field(default_factory=list)  # 药品编码列表
    max_dosage_per_time: float = 0.0   # 单次最大剂量
    dosage_unit: str = ""              # 剂量单位（如：mg, ml, g）
    reason: Optional[str] = None  # 限制原因说明

    def __post_init__(self):
        self.rule_type = RuleType.DOSAGE

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "drug_codes": self.drug_codes,
            "max_dosage_per_time": self.max_dosage_per_time,
            "dosage_unit": self.dosage_unit,
            "reason": self.reason
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DosageRule":
        return cls(
            rule_id=data["rule_id"],
            rule_type=RuleType.DOSAGE,
            description=data["description"],
            severity=Severity(data["severity"]),
            effective_date=data["effective_date"],
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_dosage_per_time=data.get("max_dosage_per_time", 0.0),
            dosage_unit=data.get("dosage_unit", ""),
            reason=data.get("reason")
        )


@dataclass
class QuantityLimitRule(DenialRule):
    """数量上限规则：单次/累计数量上限

    例如：某药品每次处方不超过XX片，累计不超过XX片/月
    """
    drug_codes: List[str] = field(default_factory=list)  # 药品编码列表
    max_quantity_per_time: Optional[float] = None  # 单次最大数量
    max_quantity_total: Optional[float] = None     # 累计最大数量
    quantity_unit: str = ""                         # 数量单位（如：片，支，盒）
    period_days: Optional[int] = None                # 统计周期（天），用于累计数量计算
    reason: Optional[str] = None  # 限制原因说明

    def __post_init__(self):
        self.rule_type = RuleType.QUANTITY_LIMIT

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "drug_codes": self.drug_codes,
            "max_quantity_per_time": self.max_quantity_per_time,
            "max_quantity_total": self.max_quantity_total,
            "quantity_unit": self.quantity_unit,
            "period_days": self.period_days,
            "reason": self.reason
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuantityLimitRule":
        return cls(
            rule_id=data["rule_id"],
            rule_type=RuleType.QUANTITY_LIMIT,
            description=data["description"],
            severity=Severity(data["severity"]),
            effective_date=data["effective_date"],
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_quantity_per_time=data.get("max_quantity_per_time"),
            max_quantity_total=data.get("max_quantity_total"),
            quantity_unit=data.get("quantity_unit", ""),
            period_days=data.get("period_days"),
            reason=data.get("reason")
        )


# 以下为医嘱/计费/患者数据模型（Task #4 扩展内容，提前定义便于引用）

@dataclass
class Order:
    """医嘱数据模型"""
    order_id: str
    patient_id: str
    doctor_id: str
    dept_id: str
    drug_code: str
    drug_name: str
    dosage: float
    unit: str
    order_time: str
    diagnosis_codes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Order":
        return cls(**data)


@dataclass
class BillingItem:
    """计费项数据模型"""
    billing_id: str
    patient_id: str
    item_code: str
    item_name: str
    quantity: float
    unit_price: float
    amount: float
    billing_time: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BillingItem":
        return cls(**data)


@dataclass
class Patient:
    """患者数据模型"""
    patient_id: str
    age: int
    gender: str
    admission_date: str
    discharge_date: Optional[str] = None
    diagnosis_codes: List[str] = field(default_factory=list)
    drg_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Patient":
        return cls(**data)
