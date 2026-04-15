"""规则一致性检测模块

检测医保拒付规则库内部的冲突和矛盾：
- 适应症规则与互斥规则之间的矛盾（如：规则A说药品A可用于诊断B，但规则B说药品A与诊断B互斥）
- 剂量规则之间的矛盾（如：同一药品有两个不同的单次剂量上限）
- 数量上限规则之间的矛盾（如：同一药品有两个不同的累计数量上限）
- 疗程规则之间的矛盾（如：同一药品有两个不同的最大天数限制）
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

from src.models import (
    DenialRule,
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    RuleType,
)


class ConflictType(Enum):
    """冲突类型枚举"""
    INDICATION_VS_MUTUAL_EXCLUSION = "indication_vs_mutual_exclusion"  # 适应症 vs 互斥冲突
    DOSAGE_CONFLICT = "dosage_conflict"  # 剂量上限冲突
    QUANTITY_LIMIT_CONFLICT = "quantity_limit_conflict"  # 数量上限冲突
    DURATION_CONFLICT = "duration_conflict"  # 疗程天数冲突


@dataclass
class ConflictPair:
    """冲突规则对"""
    rule_id_1: str  # 规则1 ID
    rule_id_2: str  # 规则2 ID
    conflict_type: ConflictType  # 冲突类型
    description: str  # 冲突描述
    drug_codes: List[str] = field(default_factory=list)  # 涉及的药品编码
    detail: Optional[str] = None  # 详细说明

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id_1": self.rule_id_1,
            "rule_id_2": self.rule_id_2,
            "conflict_type": self.conflict_type.value,
            "description": self.description,
            "drug_codes": self.drug_codes,
            "detail": self.detail
        }


class ConsistencyChecker:
    """规则一致性检测器

    检测规则库中的冲突规则对，包括：
    1. 适应症规则与互斥规则之间的矛盾
    2. 剂量规则之间的矛盾
    3. 数量上限规则之间的矛盾
    4. 疗程规则之间的矛盾
    """

    def __init__(self):
        self.rules: List[DenialRule] = []
        self.conflicts: List[ConflictPair] = []

    def load_rules(self, rules: List[DenialRule]) -> None:
        """加载规则列表

        Args:
            rules: 规则对象列表
        """
        self.rules = rules
        self.conflicts = []

    def detect_conflicts(self) -> List[ConflictPair]:
        """检测所有规则冲突

        Returns:
            冲突规则对列表
        """
        self.conflicts = []

        # 按规则类型分组
        mutual_exclusion_rules = [r for r in self.rules if isinstance(r, MutualExclusionRule)]
        indication_rules = [r for r in self.rules if isinstance(r, IndicationRule)]
        dosage_rules = [r for r in self.rules if isinstance(r, DosageRule)]
        quantity_limit_rules = [r for r in self.rules if isinstance(r, QuantityLimitRule)]
        duration_rules = [r for r in self.rules if isinstance(r, DurationRule)]

        # 1. 检测适应症规则与互斥规则之间的冲突
        self._detect_indication_vs_mutual_exclusion(indication_rules, mutual_exclusion_rules)

        # 2. 检测剂量规则之间的冲突
        self._detect_dosage_conflicts(dosage_rules)

        # 3. 检测数量上限规则之间的冲突
        self._detect_quantity_limit_conflicts(quantity_limit_rules)

        # 4. 检测疗程规则之间的冲突
        self._detect_duration_conflicts(duration_rules)

        return self.conflicts

    def _detect_indication_vs_mutual_exclusion(
        self,
        indication_rules: List[IndicationRule],
        mutual_exclusion_rules: List[MutualExclusionRule]
    ) -> None:
        """检测适应症规则与互斥规则之间的冲突

        冲突条件：适应症规则允许（药品X + 诊断Y），
                 但互斥规则禁止（药品X + 诊断Y）

        Args:
            indication_rules: 适应症规则列表
            mutual_exclusion_rules: 互斥规则列表
        """
        for ind_rule in indication_rules:
            for me_rule in mutual_exclusion_rules:
                # 检查是否有共同的药品编码
                common_drugs = set(ind_rule.drug_codes) & set(me_rule.drug_codes)
                if not common_drugs:
                    continue

                # 检查是否有互斥诊断编码在适应症允许列表中
                for diag in me_rule.diagnosis_codes:
                    if diag in ind_rule.allowed_diagnosis_codes:
                        # 发现冲突！
                        conflict = ConflictPair(
                            rule_id_1=ind_rule.rule_id,
                            rule_id_2=me_rule.rule_id,
                            conflict_type=ConflictType.INDICATION_VS_MUTUAL_EXCLUSION,
                            description=f"适应症规则允许药品用于诊断，但互斥规则禁止该药品与该诊断同时使用",
                            drug_codes=list(common_drugs),
                            detail=(
                                f"适应症规则（{ind_rule.rule_id}）允许药品 {common_drugs} "
                                f"用于诊断 {ind_rule.allowed_diagnosis_codes}，"
                                f"但互斥规则（{me_rule.rule_id}）禁止药品 {common_drugs} "
                                f"与诊断 {me_rule.diagnosis_codes} 同时使用。"
                            )
                        )
                        self.conflicts.append(conflict)

    def _detect_dosage_conflicts(self, dosage_rules: List[DosageRule]) -> None:
        """检测剂量规则之间的冲突

        冲突条件：同一药品有两个不同的单次剂量上限

        Args:
            dosage_rules: 剂量规则列表
        """
        # 按药品编码分组
        drug_to_rules: Dict[str, List[DosageRule]] = {}
        for rule in dosage_rules:
            for drug_code in rule.drug_codes:
                if drug_code not in drug_to_rules:
                    drug_to_rules[drug_code] = []
                drug_to_rules[drug_code].append(rule)

        # 检测每个药品的剂量冲突
        for drug_code, rules in drug_to_rules.items():
            if len(rules) < 2:
                continue

            # 比较所有规则的剂量上限
            for i in range(len(rules)):
                for j in range(i + 1, len(rules)):
                    rule1 = rules[i]
                    rule2 = rules[j]

                    # 如果剂量上限不同，则存在冲突
                    if rule1.max_dosage_per_time != rule2.max_dosage_per_time:
                        conflict = ConflictPair(
                            rule_id_1=rule1.rule_id,
                            rule_id_2=rule2.rule_id,
                            conflict_type=ConflictType.DOSAGE_CONFLICT,
                            description=f"同一药品有两个不同的单次剂量上限",
                            drug_codes=[drug_code],
                            detail=(
                                f"规则（{rule1.rule_id}）规定药品 {drug_code} "
                                f"单次剂量上限为 {rule1.max_dosage_per_time}{rule1.dosage_unit}，"
                                f"规则（{rule2.rule_id}）规定为 {rule2.max_dosage_per_time}{rule2.dosage_unit}。"
                            )
                        )
                        self.conflicts.append(conflict)

    def _detect_quantity_limit_conflicts(self, quantity_limit_rules: List[QuantityLimitRule]) -> None:
        """检测数量上限规则之间的冲突

        冲突条件：同一药品有两个不同的累计数量上限

        Args:
            quantity_limit_rules: 数量上限规则列表
        """
        # 按药品编码分组
        drug_to_rules: Dict[str, List[QuantityLimitRule]] = {}
        for rule in quantity_limit_rules:
            for drug_code in rule.drug_codes:
                if drug_code not in drug_to_rules:
                    drug_to_rules[drug_code] = []
                drug_to_rules[drug_code].append(rule)

        # 检测每个药品的数量上限冲突
        for drug_code, rules in drug_to_rules.items():
            if len(rules) < 2:
                continue

            # 比较所有规则的数量上限
            for i in range(len(rules)):
                for j in range(i + 1, len(rules)):
                    rule1 = rules[i]
                    rule2 = rules[j]

                    # 如果两个规则都有累计上限且不同，则存在冲突
                    if (rule1.max_quantity_total is not None and
                        rule2.max_quantity_total is not None and
                        rule1.max_quantity_total != rule2.max_quantity_total):
                        conflict = ConflictPair(
                            rule_id_1=rule1.rule_id,
                            rule_id_2=rule2.rule_id,
                            conflict_type=ConflictType.QUANTITY_LIMIT_CONFLICT,
                            description=f"同一药品有两个不同的累计数量上限",
                            drug_codes=[drug_code],
                            detail=(
                                f"规则（{rule1.rule_id}）规定药品 {drug_code} "
                                f"累计数量上限为 {rule1.max_quantity_total}{rule1.quantity_unit}，"
                                f"规则（{rule2.rule_id}）规定为 {rule2.max_quantity_total}{rule2.quantity_unit}。"
                            )
                        )
                        self.conflicts.append(conflict)

    def _detect_duration_conflicts(self, duration_rules: List[DurationRule]) -> None:
        """检测疗程规则之间的冲突

        冲突条件：同一药品有两个不同的最大天数限制

        Args:
            duration_rules: 疗程规则列表
        """
        # 按药品编码分组
        drug_to_rules: Dict[str, List[DurationRule]] = {}
        for rule in duration_rules:
            for drug_code in rule.drug_codes:
                if drug_code not in drug_to_rules:
                    drug_to_rules[drug_code] = []
                drug_to_rules[drug_code].append(rule)

        # 检测每个药品的疗程冲突
        for drug_code, rules in drug_to_rules.items():
            if len(rules) < 2:
                continue

            # 比较所有规则的天数限制
            for i in range(len(rules)):
                for j in range(i + 1, len(rules)):
                    rule1 = rules[i]
                    rule2 = rules[j]

                    # 如果天数限制不同，则存在冲突
                    if rule1.max_days != rule2.max_days:
                        conflict = ConflictPair(
                            rule_id_1=rule1.rule_id,
                            rule_id_2=rule2.rule_id,
                            conflict_type=ConflictType.DURATION_CONFLICT,
                            description=f"同一药品有两个不同的最大天数限制",
                            drug_codes=[drug_code],
                            detail=(
                                f"规则（{rule1.rule_id}）规定药品 {drug_code} "
                                f"最大使用天数为 {rule1.max_days} 天（累计={rule1.cumulative}），"
                                f"规则（{rule2.rule_id}）规定为 {rule2.max_days} 天（累计={rule2.cumulative}）。"
                            )
                        )
                        self.conflicts.append(conflict)

    def get_conflicts_by_type(self, conflict_type: ConflictType) -> List[ConflictPair]:
        """按类型获取冲突

        Args:
            conflict_type: 冲突类型

        Returns:
            指定类型的冲突列表
        """
        return [c for c in self.conflicts if c.conflict_type == conflict_type]

    def get_conflict_summary(self) -> Dict[str, int]:
        """获取冲突统计摘要

        Returns:
            按类型统计的冲突数量
        """
        summary = {}
        for conflict_type in ConflictType:
            summary[conflict_type.value] = len(self.get_conflicts_by_type(conflict_type))
        return summary

    def has_conflicts(self) -> bool:
        """检查是否存在冲突

        Returns:
            如果存在冲突返回 True
        """
        return len(self.conflicts) > 0
