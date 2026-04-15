"""CSP拒付验证引擎模块

使用python-constraint库实现医保拒付规则的CSP（约束满足问题）建模与求解。
将各类拒付规则转换为CSP约束，批量验证医嘱数据的合规性。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime
import constraint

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


@dataclass
class ViolationResult:
    """违规结果数据模型"""
    patient_id: str
    order_id: str
    rule_id: str
    violation_type: str
    description: str
    severity: str = "medium"
    drug_code: Optional[str] = None
    diagnosis_code: Optional[str] = None
    actual_value: Optional[Any] = None
    expected_value: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "order_id": self.order_id,
            "rule_id": self.rule_id,
            "violation_type": self.violation_type,
            "description": self.description,
            "severity": self.severity,
            "drug_code": self.drug_code,
            "diagnosis_code": self.diagnosis_code,
            "actual_value": self.actual_value,
            "expected_value": self.expected_value,
        }


class CSPEngine:
    """CSP验证引擎核心类

    使用python-constraint库实现约束满足问题求解。
    支持添加变量、约束，并批量验证医嘱数据的合规性。
    """

    def __init__(self):
        """初始化CSP引擎"""
        self.problem = constraint.Problem()
        self.variables: Dict[str, Any] = {}  # 变量名 -> 域值列表
        self.constraints: List[Tuple[str, callable]] = []  # (变量名列表, 约束函数)
        self.variable_domains: Dict[str, Set[Any]] = {}  # 变量名 -> 域集合
        self._initialized = False

    def add_variable(self, name: str, domain: List[Any]) -> None:
        """添加CSP变量

        Args:
            name: 变量名称
            domain: 变量域（可能的取值列表）
        """
        self.variables[name] = domain
        self.variable_domains[name] = set(domain)
        self.problem.addVariable(name, domain)
        self._initialized = False

    def add_constraint(self, func: callable, variables: List[str], name: Optional[str] = None) -> None:
        """添加CSP约束

        Args:
            func: 约束函数，接受与variables相同数量的参数，返回True表示满足约束
            variables: 约束涉及的变量列表
            name: 约束名称（可选）
        """
        self.constraints.append((variables, func))
        self.problem.addConstraint(func, variables)
        self._initialized = False

    def get_solutions(self, variable_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """求解CSP问题

        Args:
            variable_names: 指定要获取的变量名列表，None表示获取所有变量

        Returns:
            解的列表，每个解是一个字典
        """
        if not self._initialized:
            self._problem = self.problem
            self._initialized = True

        try:
            solutions = self._problem.getSolutions()
        except Exception:
            solutions = []

        if variable_names:
            return [{k: s[k] for k in variable_names if k in s} for s in solutions]
        return solutions

    def get_solution_count(self) -> int:
        """获取解的数量"""
        return len(self.get_solutions())

    def reset(self) -> None:
        """重置引擎状态，清除所有变量和约束"""
        self.problem = constraint.Problem()
        self.variables = {}
        self.constraints = []
        self.variable_domains = {}
        self._initialized = False


class MutualExclusionConstraint:
    """互斥约束实现类

    将互斥规则（药品A+诊断B不可同时）转换为CSP约束。
    """

    @staticmethod
    def create_constraint(rule: MutualExclusionRule) -> callable:
        """创建互斥约束函数

        约束条件：互斥的药品-诊断组合不能同时出现

        Args:
            rule: 互斥规则对象

        Returns:
            约束函数
        """
        drug_codes = set(rule.drug_codes)
        diagnosis_codes = set(rule.diagnosis_codes)

        def mutual_exclusion_constraint(*values) -> bool:
            """互斥约束：drug和diagnosis不能同时为指定值

            variables顺序由调用者指定，约定为[drug_code, diagnosis_code]
            如果drug_code在互斥药品列表中，则diagnosis_code不能在互斥诊断列表中
            """
            if len(values) < 2:
                return True
            drug_code, diagnosis_code = values[0], values[1]

            # 如果药品在互斥列表中，则诊断不能在互斥列表中
            if drug_code in drug_codes and diagnosis_code in diagnosis_codes:
                return False
            return True

        return mutual_exclusion_constraint

    @staticmethod
    def check_violation(
        orders: List[Order],
        patients: Dict[str, Patient],
        rule: MutualExclusionRule
    ) -> List[ViolationResult]:
        """检查互斥规则违规

        Args:
            orders: 医嘱列表
            patients: 患者字典（patient_id -> Patient）
            rule: 互斥规则

        Returns:
            违规结果列表
        """
        violations = []
        drug_codes = set(rule.drug_codes)
        diagnosis_codes = set(rule.diagnosis_codes)

        for order in orders:
            patient = patients.get(order.patient_id)
            if not patient:
                continue

            # 检查是否存在违规：药品和诊断同时在互斥列表中
            order_drug_in_exclusion = order.drug_code in drug_codes
            patient_diag_in_exclusion = any(
                diag in diagnosis_codes for diag in patient.diagnosis_codes
            )

            if order_drug_in_exclusion and patient_diag_in_exclusion:
                violation = ViolationResult(
                    patient_id=order.patient_id,
                    order_id=order.order_id,
                    rule_id=rule.rule_id,
                    violation_type="mutual_exclusion",
                    description=rule.description,
                    severity=rule.severity.value,
                    drug_code=order.drug_code,
                    diagnosis_code=next(
                        (d for d in patient.diagnosis_codes if d in diagnosis_codes),
                        None
                    ),
                    actual_value=f"药品:{order.drug_code}, 诊断:{patient.diagnosis_codes}",
                    expected_value=f"互斥：药品{drug_codes}与诊断{diagnosis_codes}不可同时出现"
                )
                violations.append(violation)

        return violations


class IndicationConstraint:
    """适应症约束实现类

    将适应症规则（药品A仅限于诊断X且需满足某检查结果）转换为CSP约束。
    """

    @staticmethod
    def create_constraint(rule: IndicationRule) -> callable:
        """创建适应症约束函数

        约束条件：药品只能在允许的诊断下使用，且需满足检查结果条件

        Args:
            rule: 适应症规则对象

        Returns:
            约束函数
        """
        allowed_diagnosis = set(rule.allowed_diagnosis_codes)

        def indication_constraint(*values) -> bool:
            """适应症约束

            如果药品在使用，其诊断必须在允许列表中
            """
            if len(values) < 2:
                return True
            drug_code, diagnosis_code = values[0], values[1]

            # 如果药品有值（非空），则诊断必须在允许列表中
            if drug_code and diagnosis_code:
                if drug_code not in [None, "", "None"]:
                    if diagnosis_code not in allowed_diagnosis:
                        return False
            return True

        return indication_constraint

    @staticmethod
    def check_violation(
        orders: List[Order],
        patients: Dict[str, Patient],
        rule: IndicationRule
    ) -> List[ViolationResult]:
        """检查适应症规则违规

        Args:
            orders: 医嘱列表
            patients: 患者字典
            rule: 适应症规则

        Returns:
            违规结果列表
        """
        violations = []
        allowed_diagnosis = set(rule.allowed_diagnosis_codes)
        drug_codes = set(rule.drug_codes)

        for order in orders:
            # 只检查规则中涉及的药品
            if order.drug_code not in drug_codes:
                continue

            patient = patients.get(order.patient_id)
            if not patient:
                continue

            # 检查诊断是否在允许列表中
            patient_diag_in_allowed = any(
                diag in allowed_diagnosis for diag in patient.diagnosis_codes
            )

            if not patient_diag_in_allowed:
                violation = ViolationResult(
                    patient_id=order.patient_id,
                    order_id=order.order_id,
                    rule_id=rule.rule_id,
                    violation_type="indication",
                    description=rule.description,
                    severity=rule.severity.value,
                    drug_code=order.drug_code,
                    diagnosis_code=next(
                        (d for d in patient.diagnosis_codes if d not in allowed_diagnosis),
                        None
                    ),
                    actual_value=f"药品:{order.drug_code}, 诊断:{patient.diagnosis_codes}",
                    expected_value=f"允许的诊断:{allowed_diagnosis}"
                )
                violations.append(violation)

        return violations


class DurationConstraint:
    """疗程约束实现类

    将疗程规则（药品A使用天数>N需额外审批）转换为CSP约束。
    支持累计天数和连续天数两种计算方式。
    """

    # 连续天数计算：超过此天数无同药品医嘱则断开（天为单位）
    CONSECUTIVE_GAP_DAYS = 2

    @staticmethod
    def _parse_order_time(order_time: str) -> datetime:
        """解析医嘱时间字符串"""
        try:
            return datetime.strptime(order_time, "%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            try:
                return datetime.strptime(order_time, "%Y-%m-%d")
            except (ValueError, TypeError):
                return datetime.now()

    @staticmethod
    def _calculate_days_between(start_time: str, end_time: str) -> float:
        """计算两个时间字符串之间的天数差"""
        start = DurationConstraint._parse_order_time(start_time)
        end = DurationConstraint._parse_order_time(end_time)
        delta = end - start
        return delta.total_seconds() / (24 * 3600)

    @classmethod
    def _calculate_cumulative_days(cls, orders: List[Order]) -> float:
        """计算累计天数（从首次到末次医嘱的总天数跨度）

        累计计算：不管中间是否有间隔，从第一次使用到最后一次使用的总天数
        """
        if not orders:
            return 0.0
        sorted_orders = sorted(orders, key=lambda o: cls._parse_order_time(o.order_time))
        first_time = sorted_orders[0].order_time
        last_time = sorted_orders[-1].order_time
        return cls._calculate_days_between(first_time, last_time) + 1  # 首日计1天

    @classmethod
    def _calculate_continuous_days(cls, orders: List[Order]) -> float:
        """计算连续天数（遇到间隔大于等于CONSECUTIVE_GAP_DAYS天则断开）

        连续计算：同药品医嘱之间间隔超过CONSECUTIVE_GAP_DAYS天则断开，
        每一段独立计算天数跨度，取最大段
        """
        if not orders:
            return 0.0

        sorted_orders = sorted(orders, key=lambda o: cls._parse_order_time(o.order_time))

        # 将医嘱分组为多个连续段
        segments: List[List[Order]] = []
        current_segment: List[Order] = [sorted_orders[0]]

        for i in range(1, len(sorted_orders)):
            prev_order = sorted_orders[i - 1]
            curr_order = sorted_orders[i]
            gap_days = cls._calculate_days_between(prev_order.order_time, curr_order.order_time)

            if gap_days >= cls.CONSECUTIVE_GAP_DAYS:
                # 断开，创建新段
                segments.append(current_segment)
                current_segment = [curr_order]
            else:
                current_segment.append(curr_order)

        # 别忘了最后一段
        segments.append(current_segment)

        # 计算每段的天数跨度，取最大值
        max_continuous_days = 0.0
        for segment in segments:
            if len(segment) == 1:
                # 只有一条医嘱：计为1天
                span = 1.0
            else:
                # 多条医嘱：计算从第一条到最后一条的天数跨度
                first_time = cls._parse_order_time(segment[0].order_time)
                last_time = cls._parse_order_time(segment[-1].order_time)
                span = cls._calculate_days_between(
                    segment[0].order_time, segment[-1].order_time
                ) + 1  # 首日计1天
            max_continuous_days = max(max_continuous_days, span)

        return max_continuous_days

    @staticmethod
    def create_constraint(rule: DurationRule) -> callable:
        """创建疗程约束函数

        约束条件：药品使用天数不得超过上限

        Args:
            rule: 疗程规则对象

        Returns:
            约束函数
        """
        max_days = rule.max_days

        def duration_constraint(*values) -> bool:
            """疗程约束

            使用天数不得超过最大天数
            values[0] 应该是在该时间段内的总天数
            """
            if len(values) < 1:
                return True
            days_used = values[0]
            if days_used is None:
                return True
            return days_used <= max_days

        return duration_constraint

    @staticmethod
    def check_violation(
        orders: List[Order],
        rule: DurationRule
    ) -> List[ViolationResult]:
        """检查疗程规则违规

        Args:
            orders: 医嘱列表
            rule: 疗程规则

        Returns:
            违规结果列表
        """
        violations = []
        drug_codes = set(rule.drug_codes)

        # 按患者分组收集每种药品的医嘱
        patient_drug_orders: Dict[Tuple[str, str], List[Order]] = {}

        for order in orders:
            if order.drug_code not in drug_codes:
                continue

            key = (order.patient_id, order.drug_code)
            if key not in patient_drug_orders:
                patient_drug_orders[key] = []
            patient_drug_orders[key].append(order)

        # 计算违规
        for (patient_id, drug_code), drug_orders in patient_drug_orders.items():
            if rule.cumulative:
                # 累计计算：从首次到末次医嘱的总天数
                days_used = DurationConstraint._calculate_cumulative_days(drug_orders)
            else:
                # 连续计算：按间隔断开，取最大连续段
                days_used = DurationConstraint._calculate_continuous_days(drug_orders)

            if days_used > rule.max_days:
                first_order = drug_orders[0]
                violation = ViolationResult(
                    patient_id=patient_id,
                    order_id=first_order.order_id,
                    rule_id=rule.rule_id,
                    violation_type="duration",
                    description=rule.description,
                    severity=rule.severity.value,
                    drug_code=drug_code,
                    actual_value=f"已使用{days_used:.1f}天",
                    expected_value=f"最大允许{rule.max_days}天"
                )
                violations.append(violation)

        return violations


class DosageConstraint:
    """剂量约束实现类

    将剂量规则（单次剂量上限）转换为CSP约束。
    """

    @staticmethod
    def create_constraint(rule: DosageRule) -> callable:
        """创建剂量约束函数

        约束条件：单次剂量不得超过上限

        Args:
            rule: 剂量规则对象

        Returns:
            约束函数
        """
        max_dosage = rule.max_dosage_per_time

        def dosage_constraint(*values) -> bool:
            """剂量约束

            单次剂量不得超过最大剂量
            values[0] 应为 dosage 值
            """
            if len(values) < 1:
                return True
            dosage = values[0]
            if dosage is None:
                return True
            return dosage <= max_dosage

        return dosage_constraint

    @staticmethod
    def check_violation(
        orders: List[Order],
        rule: DosageRule
    ) -> List[ViolationResult]:
        """检查剂量规则违规

        Args:
            orders: 医嘱列表
            rule: 剂量规则

        Returns:
            违规结果列表
        """
        violations = []
        drug_codes = set(rule.drug_codes)

        for order in orders:
            if order.drug_code not in drug_codes:
                continue

            if order.dosage > rule.max_dosage_per_time:
                violation = ViolationResult(
                    patient_id=order.patient_id,
                    order_id=order.order_id,
                    rule_id=rule.rule_id,
                    violation_type="dosage",
                    description=rule.description,
                    severity=rule.severity.value,
                    drug_code=order.drug_code,
                    actual_value=f"{order.dosage}{order.unit}",
                    expected_value=f"最大{rule.max_dosage_per_time}{rule.dosage_unit}"
                )
                violations.append(violation)

        return violations


class QuantityLimitConstraint:
    """数量上限约束实现类

    将数量上限规则（单次/累计数量上限）转换为CSP约束。
    """

    @staticmethod
    def create_constraint(rule: QuantityLimitRule) -> callable:
        """创建数量上限约束函数

        约束条件：单次/累计数量不得超过上限

        Args:
            rule: 数量上限规则对象

        Returns:
            约束函数
        """
        max_per_time = rule.max_quantity_per_time
        max_total = rule.max_quantity_total

        def quantity_limit_constraint(*values) -> bool:
            """数量上限约束

            单次/累计数量不得超过上限
            values[0] 应为 quantity 值
            """
            if len(values) < 1:
                return True
            quantity = values[0]
            if quantity is None:
                return True

            if max_per_time is not None and quantity > max_per_time:
                return False
            if max_total is not None and quantity > max_total:
                return False
            return True

        return quantity_limit_constraint

    @staticmethod
    def check_violation(
        orders: List[Order],
        rule: QuantityLimitRule
    ) -> List[ViolationResult]:
        """检查数量上限规则违规

        Args:
            orders: 医嘱列表
            rule: 数量上限规则

        Returns:
            违规结果列表
        """
        violations = []
        drug_codes = set(rule.drug_codes)

        # 按患者分组统计每种药品的数量
        patient_drug_qty: Dict[Tuple[str, str], float] = {}
        patient_drug_first_order: Dict[Tuple[str, str], Order] = {}

        for order in orders:
            if order.drug_code not in drug_codes:
                continue

            key = (order.patient_id, order.drug_code)
            if key not in patient_drug_qty:
                patient_drug_qty[key] = 0
                patient_drug_first_order[key] = order

            patient_drug_qty[key] += order.dosage

        # 检查违规
        for (patient_id, drug_code), total_qty in patient_drug_qty.items():
            first_order = patient_drug_first_order[(patient_id, drug_code)]

            # 检查单次上限
            if rule.max_quantity_per_time is not None:
                if first_order.dosage > rule.max_quantity_per_time:
                    violation = ViolationResult(
                        patient_id=patient_id,
                        order_id=first_order.order_id,
                        rule_id=rule.rule_id,
                        violation_type="quantity_limit",
                        description=rule.description,
                        severity=rule.severity.value,
                        drug_code=drug_code,
                        actual_value=f"单次{first_order.dosage}{first_order.unit}",
                        expected_value=f"单次最大{rule.max_quantity_per_time}{rule.quantity_unit}"
                    )
                    violations.append(violation)

            # 检查累计上限
            if rule.max_quantity_total is not None:
                if total_qty > rule.max_quantity_total:
                    violation = ViolationResult(
                        patient_id=patient_id,
                        order_id=first_order.order_id,
                        rule_id=rule.rule_id,
                        violation_type="quantity_limit",
                        description=rule.description,
                        severity=rule.severity.value,
                        drug_code=drug_code,
                        actual_value=f"累计{total_qty}{first_order.unit}",
                        expected_value=f"累计最大{rule.max_quantity_total}{rule.quantity_unit}"
                    )
                    violations.append(violation)

        return violations


# 约束类型映射表
CONSTRAINT_MAPPING = {
    RuleType.MUTUAL_EXCLUSION: MutualExclusionConstraint,
    RuleType.INDICATION: IndicationConstraint,
    RuleType.DURATION: DurationConstraint,
    RuleType.DOSAGE: DosageConstraint,
    RuleType.QUANTITY_LIMIT: QuantityLimitConstraint,
}
