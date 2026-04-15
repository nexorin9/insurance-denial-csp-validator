"""规则解析器模块

提供各类医保拒付规则的解析器：
- RuleParser: 解析器基类
- MutualExclusionParser: 互斥规则解析器
- IndicationParser: 适应症规则解析器
- DurationParser: 疗程规则解析器
- DosageParser: 剂量规则解析器
- QuantityLimitParser: 数量上限规则解析器
"""

import json
import os
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from src.models import (
    DenialRule,
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    RuleType,
    Severity,
)


class RuleParser(ABC):
    """规则解析器基类"""

    def __init__(self):
        self.rules: List[DenialRule] = []

    @abstractmethod
    def parse(self, data: Dict[str, Any]) -> DenialRule:
        """解析单条规则数据"""
        pass

    def from_file(self, file_path: str) -> List[DenialRule]:
        """从JSON文件加载规则

        Args:
            file_path: JSON文件路径

        Returns:
            规则对象列表
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"规则文件不存在: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        rules = []
        rules_data = data.get("rules", [])
        for rule_data in rules_data:
            try:
                rule = self.parse(rule_data)
                rules.append(rule)
            except Exception as e:
                raise ValueError(f"解析规则失败 {rule_data.get('rule_id', 'unknown')}: {e}")

        self.rules = rules
        return rules

    def to_file(self, file_path: str, rules: Optional[List[DenialRule]] = None) -> None:
        """将规则保存到JSON文件

        Args:
            file_path: JSON文件路径
            rules: 规则列表，默认为 self.rules
        """
        rules = rules or self.rules
        output = {
            "rules": [rule.to_dict() for rule in rules]
        }

        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)

    def get_rules(self) -> List[DenialRule]:
        """获取已解析的规则列表"""
        return self.rules


class MutualExclusionParser(RuleParser):
    """互斥规则解析器

    解析互斥规则（药品A+诊断B不可同时使用）
    """

    def parse(self, data: Dict[str, Any]) -> MutualExclusionRule:
        """解析互斥规则数据

        Args:
            data: 包含互斥规则字段的字典

        Returns:
            MutualExclusionRule 对象
        """
        # 支持 severity 字段为字符串或枚举值
        severity_value = data.get("severity", "medium")
        if isinstance(severity_value, str):
            severity = Severity(severity_value.lower())
        else:
            severity = severity_value

        rule = MutualExclusionRule(
            rule_id=data["rule_id"],
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description=data.get("description", ""),
            severity=severity,
            effective_date=data.get("effective_date", ""),
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            diagnosis_codes=data.get("diagnosis_codes", []),
            reason=data.get("reason"),
        )
        return rule


class IndicationParser(RuleParser):
    """适应症规则解析器

    解析适应症限定规则（药品A仅限于诊断X且需满足某检查结果）
    """

    def parse(self, data: Dict[str, Any]) -> IndicationRule:
        """解析适应症规则数据

        Args:
            data: 包含适应症规则字段的字典

        Returns:
            IndicationRule 对象
        """
        severity_value = data.get("severity", "medium")
        if isinstance(severity_value, str):
            severity = Severity(severity_value.lower())
        else:
            severity = severity_value

        rule = IndicationRule(
            rule_id=data["rule_id"],
            rule_type=RuleType.INDICATION,
            description=data.get("description", ""),
            severity=severity,
            effective_date=data.get("effective_date", ""),
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            allowed_diagnosis_codes=data.get("allowed_diagnosis_codes", []),
            required_test_results=data.get("required_test_results", []),
            reason=data.get("reason"),
        )
        return rule


class DurationParser(RuleParser):
    """疗程规则解析器

    解析超疗程约束（药品A使用天数>N需额外审批）
    """

    def parse(self, data: Dict[str, Any]) -> DurationRule:
        """解析疗程规则数据

        Args:
            data: 包含疗程规则字段的字典

        Returns:
            DurationRule 对象
        """
        severity_value = data.get("severity", "medium")
        if isinstance(severity_value, str):
            severity = Severity(severity_value.lower())
        else:
            severity = severity_value

        rule = DurationRule(
            rule_id=data["rule_id"],
            rule_type=RuleType.DURATION,
            description=data.get("description", ""),
            severity=severity,
            effective_date=data.get("effective_date", ""),
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_days=data.get("max_days", 0),
            cumulative=data.get("cumulative", False),
            require_approval=data.get("require_approval", True),
            approval_dept=data.get("approval_dept"),
            reason=data.get("reason"),
        )
        return rule


class DosageParser(RuleParser):
    """剂量规则解析器

    解析剂量上限规则（药品A单次剂量上限）
    """

    def parse(self, data: Dict[str, Any]) -> DosageRule:
        """解析剂量规则数据

        Args:
            data: 包含剂量规则字段的字典

        Returns:
            DosageRule 对象
        """
        severity_value = data.get("severity", "medium")
        if isinstance(severity_value, str):
            severity = Severity(severity_value.lower())
        else:
            severity = severity_value

        rule = DosageRule(
            rule_id=data["rule_id"],
            rule_type=RuleType.DOSAGE,
            description=data.get("description", ""),
            severity=severity,
            effective_date=data.get("effective_date", ""),
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_dosage_per_time=data.get("max_dosage_per_time", 0.0),
            dosage_unit=data.get("dosage_unit", ""),
            reason=data.get("reason"),
        )
        return rule


class QuantityLimitParser(RuleParser):
    """数量上限规则解析器

    解析数量上限规则（药品A单次/累计数量上限）
    """

    def parse(self, data: Dict[str, Any]) -> QuantityLimitRule:
        """解析数量上限规则数据

        Args:
            data: 包含数量上限规则字段的字典

        Returns:
            QuantityLimitRule 对象
        """
        severity_value = data.get("severity", "medium")
        if isinstance(severity_value, str):
            severity = Severity(severity_value.lower())
        else:
            severity = severity_value

        rule = QuantityLimitRule(
            rule_id=data["rule_id"],
            rule_type=RuleType.QUANTITY_LIMIT,
            description=data.get("description", ""),
            severity=severity,
            effective_date=data.get("effective_date", ""),
            remark=data.get("remark"),
            drug_codes=data.get("drug_codes", []),
            max_quantity_per_time=data.get("max_quantity_per_time"),
            max_quantity_total=data.get("max_quantity_total"),
            quantity_unit=data.get("quantity_unit", ""),
            period_days=data.get("period_days"),
            reason=data.get("reason"),
        )
        return rule
