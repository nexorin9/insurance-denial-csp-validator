"""一致性检测模块测试

测试 ConsistencyChecker 类的功能：
1. 适应症规则与互斥规则冲突检测
2. 剂量规则冲突检测
3. 数量上限规则冲突检测
4. 疗程规则冲突检测
"""

import pytest
from src.consistency_checker import (
    ConsistencyChecker,
    ConflictPair,
    ConflictType,
)
from src.models import (
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    RuleType,
    Severity,
)


class TestConsistencyCheckerInit:
    """测试一致性检测器初始化"""

    def test_init(self):
        """测试初始化"""
        checker = ConsistencyChecker()
        assert checker.rules == []
        assert checker.conflicts == []


class TestIndicationVsMutualExclusion:
    """测试适应症规则与互斥规则冲突检测"""

    def test_no_conflict_when_drugs_different(self):
        """药品编码不同时无冲突"""
        # 适应症规则：药品A可用于诊断X
        ind_rule = IndicationRule(
            rule_id="IND001",
            rule_type=RuleType.INDICATION,
            description="药品A可用于诊断X",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            allowed_diagnosis_codes=["diag_X"],
            required_test_results=[],
            reason="测试"
        )
        # 互斥规则：药品B与诊断Y互斥
        me_rule = MutualExclusionRule(
            rule_id="ME001",
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description="药品B与诊断Y互斥",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_B"],
            diagnosis_codes=["diag_Y"],
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([ind_rule, me_rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_no_conflict_when_diagnosis_not_in_allowed_list(self):
        """互斥诊断不在适应症允许列表中时无冲突"""
        # 适应症规则：药品A可用于诊断X
        ind_rule = IndicationRule(
            rule_id="IND001",
            rule_type=RuleType.INDICATION,
            description="药品A可用于诊断X",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            allowed_diagnosis_codes=["diag_X"],
            required_test_results=[],
            reason="测试"
        )
        # 互斥规则：药品A与诊断Y互斥（诊断Y不在允许列表中）
        me_rule = MutualExclusionRule(
            rule_id="ME001",
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description="药品A与诊断Y互斥",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            diagnosis_codes=["diag_Y"],  # diag_Y 不在 allowed_diagnosis_codes 中
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([ind_rule, me_rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_conflict_detected(self):
        """检测到适应症与互斥规则冲突"""
        # 适应症规则：药品A可用于诊断X
        ind_rule = IndicationRule(
            rule_id="IND001",
            rule_type=RuleType.INDICATION,
            description="药品A可用于诊断X",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            allowed_diagnosis_codes=["diag_X", "diag_Y"],  # 包含 diag_Y
            required_test_results=[],
            reason="测试"
        )
        # 互斥规则：药品A与诊断Y互斥
        me_rule = MutualExclusionRule(
            rule_id="ME001",
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description="药品A与诊断Y互斥",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],  # 同一药品
            diagnosis_codes=["diag_Y"],  # diag_Y 在适应症允许列表中
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([ind_rule, me_rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == ConflictType.INDICATION_VS_MUTUAL_EXCLUSION
        assert conflicts[0].rule_id_1 == "IND001"
        assert conflicts[0].rule_id_2 == "ME001"
        assert "drug_A" in conflicts[0].drug_codes
        assert "适应症规则允许" in conflicts[0].description


class TestDosageConflicts:
    """测试剂量规则冲突检测"""

    def test_no_conflict_with_single_rule(self):
        """单个剂量规则无冲突"""
        rule = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_no_conflict_when_same_limit(self):
        """相同剂量上限无冲突"""
        rule1 = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )
        rule2 = DosageRule(
            rule_id="DOS002",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限也是100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,  # 相同上限
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_conflict_detected(self):
        """检测到剂量上限冲突"""
        rule1 = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )
        rule2 = DosageRule(
            rule_id="DOS002",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限200mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=200.0,  # 不同上限
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == ConflictType.DOSAGE_CONFLICT
        assert conflicts[0].rule_id_1 == "DOS001"
        assert conflicts[0].rule_id_2 == "DOS002"
        assert "drug_A" in conflicts[0].drug_codes


class TestQuantityLimitConflicts:
    """测试数量上限规则冲突检测"""

    def test_no_conflict_with_single_rule(self):
        """单个数量上限规则无冲突"""
        rule = QuantityLimitRule(
            rule_id="QL001",
            rule_type=RuleType.QUANTITY_LIMIT,
            description="药品A累计数量上限",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_quantity_per_time=10.0,
            max_quantity_total=30.0,
            quantity_unit="片",
            period_days=30,
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_no_conflict_when_only_one_has_total_limit(self):
        """只有一个规则有累计上限时无冲突"""
        rule1 = QuantityLimitRule(
            rule_id="QL001",
            rule_type=RuleType.QUANTITY_LIMIT,
            description="药品A单次上限",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_quantity_per_time=10.0,
            max_quantity_total=None,  # 无累计上限
            quantity_unit="片",
            reason="测试"
        )
        rule2 = QuantityLimitRule(
            rule_id="QL002",
            rule_type=RuleType.QUANTITY_LIMIT,
            description="药品A累计上限",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_quantity_per_time=None,
            max_quantity_total=30.0,  # 有累计上限
            quantity_unit="片",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_conflict_detected(self):
        """检测到数量上限冲突"""
        rule1 = QuantityLimitRule(
            rule_id="QL001",
            rule_type=RuleType.QUANTITY_LIMIT,
            description="药品A累计上限30片",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_quantity_total=30.0,
            quantity_unit="片",
            reason="测试"
        )
        rule2 = QuantityLimitRule(
            rule_id="QL002",
            rule_type=RuleType.QUANTITY_LIMIT,
            description="药品A累计上限50片",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_quantity_total=50.0,  # 不同上限
            quantity_unit="片",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == ConflictType.QUANTITY_LIMIT_CONFLICT
        assert conflicts[0].rule_id_1 == "QL001"
        assert conflicts[0].rule_id_2 == "QL002"


class TestDurationConflicts:
    """测试疗程规则冲突检测"""

    def test_no_conflict_with_single_rule(self):
        """单个疗程规则无冲突"""
        rule = DurationRule(
            rule_id="DUR001",
            rule_type=RuleType.DURATION,
            description="药品A最大疗程",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_days=7,
            cumulative=False,
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_no_conflict_when_same_days(self):
        """相同天数限制无冲突"""
        rule1 = DurationRule(
            rule_id="DUR001",
            rule_type=RuleType.DURATION,
            description="药品A最大疗程7天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_days=7,
            cumulative=False,
            reason="测试"
        )
        rule2 = DurationRule(
            rule_id="DUR002",
            rule_type=RuleType.DURATION,
            description="药品A最大疗程也是7天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_days=7,  # 相同天数
            cumulative=True,  # 不同计算方式
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 0

    def test_conflict_detected(self):
        """检测到疗程天数冲突"""
        rule1 = DurationRule(
            rule_id="DUR001",
            rule_type=RuleType.DURATION,
            description="药品A最大疗程7天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_days=7,
            cumulative=False,
            reason="测试"
        )
        rule2 = DurationRule(
            rule_id="DUR002",
            rule_type=RuleType.DURATION,
            description="药品A最大疗程14天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_days=14,  # 不同天数
            cumulative=False,
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        conflicts = checker.detect_conflicts()

        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == ConflictType.DURATION_CONFLICT
        assert conflicts[0].rule_id_1 == "DUR001"
        assert conflicts[0].rule_id_2 == "DUR002"


class TestGetConflictsByType:
    """测试按类型获取冲突"""

    def test_get_conflicts_by_type(self):
        """测试按类型过滤"""
        # 剂量冲突
        rule1 = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )
        rule2 = DosageRule(
            rule_id="DOS002",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限200mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=200.0,
            dosage_unit="mg",
            reason="测试"
        )
        # 疗程冲突
        rule3 = DurationRule(
            rule_id="DUR001",
            rule_type=RuleType.DURATION,
            description="药品B最大疗程7天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_B"],
            max_days=7,
            cumulative=False,
            reason="测试"
        )
        rule4 = DurationRule(
            rule_id="DUR002",
            rule_type=RuleType.DURATION,
            description="药品B最大疗程14天",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_B"],
            max_days=14,
            cumulative=False,
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2, rule3, rule4])
        checker.detect_conflicts()

        dosage_conflicts = checker.get_conflicts_by_type(ConflictType.DOSAGE_CONFLICT)
        assert len(dosage_conflicts) == 1
        assert dosage_conflicts[0].rule_id_1 == "DOS001"

        duration_conflicts = checker.get_conflicts_by_type(ConflictType.DURATION_CONFLICT)
        assert len(duration_conflicts) == 1
        assert duration_conflicts[0].rule_id_1 == "DUR001"


class TestConflictSummary:
    """测试冲突统计摘要"""

    def test_get_conflict_summary(self):
        """测试获取冲突统计"""
        rule1 = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )
        rule2 = DosageRule(
            rule_id="DOS002",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限200mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=200.0,
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        checker.detect_conflicts()

        summary = checker.get_conflict_summary()
        assert summary["dosage_conflict"] == 1
        assert summary["indication_vs_mutual_exclusion"] == 0
        assert summary["quantity_limit_conflict"] == 0
        assert summary["duration_conflict"] == 0


class TestHasConflicts:
    """测试冲突存在判断"""

    def test_has_conflicts_true(self):
        """存在冲突时返回True"""
        rule1 = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )
        rule2 = DosageRule(
            rule_id="DOS002",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限200mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=200.0,
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule1, rule2])
        checker.detect_conflicts()

        assert checker.has_conflicts() is True

    def test_has_conflicts_false(self):
        """不存在冲突时返回False"""
        rule = DosageRule(
            rule_id="DOS001",
            rule_type=RuleType.DOSAGE,
            description="药品A单次剂量上限100mg",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["drug_A"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="测试"
        )

        checker = ConsistencyChecker()
        checker.load_rules([rule])
        checker.detect_conflicts()

        assert checker.has_conflicts() is False


class TestConflictPairSerialization:
    """测试冲突规则对序列化"""

    def test_to_dict(self):
        """测试 ConflictPair 序列化"""
        conflict = ConflictPair(
            rule_id_1="RULE001",
            rule_id_2="RULE002",
            conflict_type=ConflictType.DOSAGE_CONFLICT,
            description="剂量上限冲突",
            drug_codes=["drug_A", "drug_B"],
            detail="详细说明"
        )

        d = conflict.to_dict()
        assert d["rule_id_1"] == "RULE001"
        assert d["rule_id_2"] == "RULE002"
        assert d["conflict_type"] == "dosage_conflict"
        assert d["description"] == "剂量上限冲突"
        assert d["drug_codes"] == ["drug_A", "drug_B"]
        assert d["detail"] == "详细说明"
