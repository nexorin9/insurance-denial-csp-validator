"""医保拒付验证器

组合规则加载器和CSP引擎，批量验证医嘱/计费数据的合规性。
输出Ledger式违规清单，按科室/医生/规则类型聚合。
"""

from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import pandas as pd

from src.models import (
    DenialRule,
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    Order,
    Patient,
    RuleType,
)
from src.rule_loader import RuleLoader
from src.csp_engine import (
    CSPEngine,
    ViolationResult,
    MutualExclusionConstraint,
    IndicationConstraint,
    DurationConstraint,
    DosageConstraint,
    QuantityLimitConstraint,
    CONSTRAINT_MAPPING,
)


class ValidationResult:
    """验证结果聚合"""

    def __init__(self):
        self.violations: List[ViolationResult] = []
        self._by_dept: Dict[str, List[ViolationResult]] = defaultdict(list)
        self._by_doctor: Dict[str, List[ViolationResult]] = defaultdict(list)
        self._by_rule_type: Dict[str, List[ViolationResult]] = defaultdict(list)
        self._by_severity: Dict[str, List[ViolationResult]] = defaultdict(list)

    def add_violation(self, violation: ViolationResult) -> None:
        """添加违规结果"""
        self.violations.append(violation)

    def add_violations(self, violations: List[ViolationResult]) -> None:
        """批量添加违规结果"""
        for v in violations:
            self.add_violation(v)

    def _ensure_built(self) -> None:
        """延迟构建索引"""
        if self._by_dept:
            return  # 已构建

        for v in self.violations:
            self._by_dept["unknown"].append(v)
            self._by_doctor["unknown"].append(v)
            self._by_rule_type[v.violation_type].append(v)
            self._by_severity[v.severity].append(v)

    def get_violations_by_dept(self) -> Dict[str, List[ViolationResult]]:
        """按科室获取违规"""
        self._ensure_built()
        return dict(self._by_dept)

    def get_violations_by_doctor(self) -> Dict[str, List[ViolationResult]]:
        """按医生获取违规"""
        self._ensure_built()
        return dict(self._by_doctor)

    def get_violations_by_rule_type(self) -> Dict[str, List[ViolationResult]]:
        """按规则类型获取违规"""
        self._ensure_built()
        return dict(self._by_rule_type)

    def get_violations_by_severity(self) -> Dict[str, List[ViolationResult]]:
        """按严重程度获取违规"""
        self._ensure_built()
        return dict(self._by_severity)

    def get_summary(self) -> Dict[str, Any]:
        """获取验证摘要"""
        self._ensure_built()
        return {
            "total_violations": len(self.violations),
            "by_rule_type": {k: len(v) for k, v in self._by_rule_type.items()},
            "by_severity": {k: len(v) for k, v in self._by_severity.items()},
            "rule_type_count": len(self._by_rule_type),
            "unique_patients": len(set(v.patient_id for v in self.violations)),
            "unique_orders": len(set(v.order_id for v in self.violations)),
        }

    def to_dataframe(self) -> pd.DataFrame:
        """转换为pandas DataFrame"""
        if not self.violations:
            return pd.DataFrame()

        data = [v.to_dict() for v in self.violations]
        return pd.DataFrame(data)


class Validator:
    """医保拒付验证器主类

    组合规则加载器和CSP引擎，批量验证医嘱数据的合规性。
    支持多种规则类型：互斥、适应症、疗程、剂量、数量上限。
    """

    def __init__(self, rules_dir: Optional[str] = None):
        """初始化验证器

        Args:
            rules_dir: 规则文件目录路径
        """
        self.rules_dir = rules_dir
        self.rule_loader = RuleLoader(rules_dir)
        self.rules: List[DenialRule] = []
        self._rules_by_type: Dict[RuleType, List[DenialRule]] = {}
        self._patients: Dict[str, Patient] = {}
        self._orders: List[Order] = []

    def load_rules(self, rules_dir: Optional[str] = None) -> int:
        """加载规则

        Args:
            rules_dir: 规则目录路径，若为None则使用初始化时指定的目录

        Returns:
            加载的规则数量
        """
        target_dir = rules_dir or self.rules_dir
        if target_dir is None:
            raise ValueError("未指定规则目录")

        self.rules = self.rule_loader.load_all(target_dir)
        self._build_rules_index()
        return len(self.rules)

    def _build_rules_index(self) -> None:
        """按规则类型构建索引"""
        self._rules_by_type = {}
        for rule in self.rules:
            if rule.rule_type not in self._rules_by_type:
                self._rules_by_type[rule.rule_type] = []
            self._rules_by_type[rule.rule_type].append(rule)

    def load_orders(self, orders: List[Order]) -> int:
        """加载医嘱数据

        Args:
            orders: 医嘱列表

        Returns:
            加载的医嘱数量
        """
        self._orders = orders
        return len(orders)

    def load_patients(self, patients: Dict[str, Patient]) -> None:
        """加载患者数据

        Args:
            patients: 患者字典（patient_id -> Patient）
        """
        self._patients = patients

    def validate_orders(
        self,
        orders: Optional[List[Order]] = None,
        patients: Optional[Dict[str, Patient]] = None,
    ) -> ValidationResult:
        """批量验证医嘱数据

        Args:
            orders: 医嘱列表，若为None则使用load_orders加载的数据
            patients: 患者字典，若为None则使用load_patients加载的数据

        Returns:
            验证结果
        """
        target_orders = orders if orders is not None else self._orders
        target_patients = patients if patients is not None else self._patients

        result = ValidationResult()

        # 按规则类型分发验证
        for rule_type, rules in self._rules_by_type.items():
            for rule in rules:
                violations = self._validate_rule(rule, target_orders, target_patients)
                result.add_violations(violations)

        return result

    def _validate_rule(
        self,
        rule: DenialRule,
        orders: List[Order],
        patients: Dict[str, Patient],
    ) -> List[ViolationResult]:
        """验证单条规则

        Args:
            rule: 规则
            orders: 医嘱列表
            patients: 患者字典

        Returns:
            违规结果列表
        """
        constraint_class = CONSTRAINT_MAPPING.get(rule.rule_type)
        if constraint_class is None:
            return []

        # 根据规则类型调用对应的check_violation方法
        if isinstance(rule, MutualExclusionRule):
            return MutualExclusionConstraint.check_violation(orders, patients, rule)
        elif isinstance(rule, IndicationRule):
            return IndicationConstraint.check_violation(orders, patients, rule)
        elif isinstance(rule, DurationRule):
            return DurationConstraint.check_violation(orders, rule)
        elif isinstance(rule, DosageRule):
            return DosageConstraint.check_violation(orders, rule)
        elif isinstance(rule, QuantityLimitRule):
            return QuantityLimitConstraint.check_violation(orders, rule)

        return []

    def get_violations(
        self,
        orders: Optional[List[Order]] = None,
        patients: Optional[Dict[str, Patient]] = None,
    ) -> List[ViolationResult]:
        """获取违规结果

        Args:
            orders: 医嘱列表
            patients: 患者字典

        Returns:
            违规结果列表
        """
        result = self.validate_orders(orders, patients)
        return result.violations

    def get_rule_count(self) -> int:
        """获取已加载的规则数量"""
        return len(self.rules)

    def get_rule_count_by_type(self) -> Dict[str, int]:
        """获取按类型统计的规则数量"""
        return {
            rt.value: len(rules)
            for rt, rules in self._rules_by_type.items()
        }
