"""CSP引擎约束单元测试"""
import pytest
from src.csp_engine import (
    CSPEngine,
    MutualExclusionConstraint,
    IndicationConstraint,
    DurationConstraint,
    DosageConstraint,
    QuantityLimitConstraint,
    ViolationResult
)
from src.models import (
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    Order,
    Patient,
    RuleType,
    Severity
)


class TestMutualExclusionConstraint:
    """测试互斥约束"""

    def test_create_constraint_function(self):
        """测试互斥约束函数创建"""
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="测试互斥规则",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001", "D002"],
            diagnosis_codes=["DIA001", "DIA002"]
        )

        constraint_func = MutualExclusionConstraint.create_constraint(rule)
        assert callable(constraint_func)

        # 测试约束函数：药品在互斥列表，诊断也在互斥列表 -> 违规
        result = constraint_func("D001", "DIA001")
        assert result is False, "互斥药品+互斥诊断应该违反约束"

        # 测试约束函数：药品在互斥列表，诊断不在互斥列表 -> 满足
        result = constraint_func("D001", "DIA999")
        assert result is True, "药品在互斥列表但诊断不在，应该满足约束"

        # 测试约束函数：药品不在互斥列表 -> 满足
        result = constraint_func("D999", "DIA001")
        assert result is True, "诊断在互斥列表但药品不在，应该满足约束"

    def test_check_violation_with_violation(self):
        """测试互斥违规检测 - 存在违规"""
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="重组人血小板生成素注射液与血栓性血小板减少性紫癜互斥",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["XP001", "XP002"],
            diagnosis_codes=["D69.301"]
        )

        # 创建测试医嘱：使用了互斥药品
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="XP001",
                drug_name="重组人血小板生成素注射液",
                dosage=100,
                unit="μg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        # 创建患者：患有互斥诊断
        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["D69.301"],  # 血栓性血小板减少性紫癜
                drg_code=None
            )
        }

        violations = MutualExclusionConstraint.check_violation(orders, patients, rule)

        assert len(violations) == 1, "应该检测到1条违规"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "ME001"
        assert violation.violation_type == "mutual_exclusion"
        assert violation.drug_code == "XP001"
        assert violation.diagnosis_code == "D69.301"

    def test_check_violation_no_violation(self):
        """测试互斥违规检测 - 无违规"""
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="测试互斥规则",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            diagnosis_codes=["DIA001"]
        )

        # 医嘱使用互斥药品
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="测试药品",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        # 患者没有互斥诊断
        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA999"],  # 非互斥诊断
                drg_code=None
            )
        }

        violations = MutualExclusionConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 0, "不应该检测到违规"

    def test_check_violation_multiple_orders(self):
        """测试多条医嘱的互斥违规检测"""
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="测试互斥规则",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            diagnosis_codes=["DIA001"]
        )

        # 多条医嘱
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="测试药品",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
            Order(
                order_id="ORD002",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D002",  # 非互斥药品
                drug_name="其他药品",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 11:00:00"
            )
        ]

        # 患者有互斥诊断
        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA001"],  # 互斥诊断
                drg_code=None
            )
        }

        violations = MutualExclusionConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 1, "应该只检测到1条违规（只针对D001）"

    def test_violation_result_to_dict(self):
        """测试违规结果序列化"""
        violation = ViolationResult(
            patient_id="P001",
            order_id="ORD001",
            rule_id="ME001",
            violation_type="mutual_exclusion",
            description="测试违规",
            severity="high",
            drug_code="D001",
            diagnosis_code="DIA001",
            actual_value="药品:D001, 诊断:[DIA001]",
            expected_value="互斥"
        )

        d = violation.to_dict()
        assert d["patient_id"] == "P001"
        assert d["violation_type"] == "mutual_exclusion"
        assert d["drug_code"] == "D001"
        assert d["diagnosis_code"] == "DIA001"


class TestCSPEngineMutualExclusion:
    """测试CSP引擎与互斥约束集成"""

    def test_csp_engine_add_variable(self):
        """测试CSP引擎添加变量"""
        engine = CSPEngine()
        engine.add_variable("drug", ["D001", "D002", "D003"])

        assert "drug" in engine.variables
        assert engine.variables["drug"] == ["D001", "D002", "D003"]

    def test_csp_engine_add_constraint(self):
        """测试CSP引擎添加约束"""
        engine = CSPEngine()
        engine.add_variable("drug", ["D001", "D002"])
        engine.add_variable("diag", ["DIA001", "DIA002"])

        # 添加约束：drug和diag不能同时为特定值
        def my_constraint(drug, diag):
            return not (drug == "D001" and diag == "DIA001")

        engine.add_constraint(my_constraint, ["drug", "diag"])

        assert len(engine.constraints) == 1

    def test_csp_engine_get_solutions(self):
        """测试CSP引擎求解"""
        engine = CSPEngine()
        engine.add_variable("x", [1, 2, 3])
        engine.add_variable("y", [1, 2, 3])

        # 约束: x + y <= 5
        def sum_constraint(x, y):
            return x + y <= 5

        engine.add_constraint(sum_constraint, ["x", "y"])

        solutions = engine.get_solutions()
        assert len(solutions) > 0, "应该有解"

        # 验证所有解都满足约束
        for sol in solutions:
            assert sol["x"] + sol["y"] <= 5

    def test_csp_engine_with_mutual_exclusion(self):
        """测试CSP引擎与互斥约束集成"""
        engine = CSPEngine()
        engine.add_variable("drug", ["D001", "D002", "D003"])
        engine.add_variable("diag", ["DIA001", "DIA002"])

        # 创建互斥规则
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="测试",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            diagnosis_codes=["DIA001"]
        )

        # 创建约束并添加
        constraint_func = MutualExclusionConstraint.create_constraint(rule)
        engine.add_constraint(constraint_func, ["drug", "diag"])

        # 求解
        solutions = engine.get_solutions()

        # 验证：D001和DIA001不应该同时出现
        for sol in solutions:
            if sol.get("drug") == "D001":
                assert sol.get("diag") != "DIA001", "互斥约束未被正确执行"

    def test_csp_engine_reset(self):
        """测试CSP引擎重置"""
        engine = CSPEngine()
        engine.add_variable("x", [1, 2, 3])
        engine.add_constraint(lambda x: x > 0, ["x"])

        engine.reset()

        assert len(engine.variables) == 0
        assert len(engine.constraints) == 0


class TestIndicationConstraint:
    """测试适应症约束"""

    def test_create_constraint_function(self):
        """测试适应症约束函数创建"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001", "D002"],
            allowed_diagnosis_codes=["DIA001", "DIA002"]
        )

        constraint_func = IndicationConstraint.create_constraint(rule)
        assert callable(constraint_func)

        # 测试约束函数：药品在列表，诊断在允许列表 -> 满足
        result = constraint_func("D001", "DIA001")
        assert result is True, "药品在列表且诊断在允许列表，应该满足约束"

        # 测试约束函数：药品在列表，诊断不在允许列表 -> 违规
        result = constraint_func("D001", "DIA999")
        assert result is False, "药品在列表但诊断不在允许列表，应该违反约束"

        # 测试约束函数：药品不在列表 -> 满足
        result = constraint_func("D999", "DIA001")
        assert result is True, "药品不在列表，应该满足约束"

    def test_check_violation_with_violation(self):
        """测试适应症违规检测 - 存在违规"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            allowed_diagnosis_codes=["DIA001", "DIA002"]
        )

        # 创建测试医嘱：使用了规则中的药品
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某抗菌药物",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        # 创建患者：诊断不在允许列表
        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA999"],  # 不在允许列表
                drg_code=None
            )
        }

        violations = IndicationConstraint.check_violation(orders, patients, rule)

        assert len(violations) == 1, "应该检测到1条违规"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "IND001"
        assert violation.violation_type == "indication"
        assert violation.drug_code == "D001"
        assert violation.diagnosis_code == "DIA999"

    def test_check_violation_no_violation(self):
        """测试适应症违规检测 - 无违规（诊断在允许列表）"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            allowed_diagnosis_codes=["DIA001"]
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某抗菌药物",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA001"],  # 在允许列表
                drg_code=None
            )
        }

        violations = IndicationConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 0, "诊断在允许列表时不应该检测到违规"

    def test_check_violation_no_violation_drug_not_in_rule(self):
        """测试适应症违规检测 - 药品不在规则列表中"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            allowed_diagnosis_codes=["DIA001"]
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D999",  # 不在规则药品列表中
                drug_name="其他药品",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA999"],
                drg_code=None
            )
        }

        violations = IndicationConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 0, "药品不在规则列表中不应该检测到违规"

    def test_check_violation_multiple_diagnosis(self):
        """测试多诊断情况下的适应症违规检测"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            allowed_diagnosis_codes=["DIA001"]
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某抗菌药物",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        # 患者有多个诊断，其中一个在允许列表
        patients = {
            "P001": Patient(
                patient_id="P001",
                age=45,
                gender="M",
                admission_date="2024-01-10",
                discharge_date=None,
                diagnosis_codes=["DIA001", "DIA999"],  # 混合：有一个在允许列表
                drg_code=None
            )
        }

        violations = IndicationConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 0, "患者有任一诊断在允许列表时不应该检测到违规"

    def test_check_violation_patient_not_found(self):
        """测试患者不存在时的处理"""
        rule = IndicationRule(
            rule_id="IND001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            allowed_diagnosis_codes=["DIA001"]
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某抗菌药物",
                dosage=100,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        patients = {}  # 患者不存在

        violations = IndicationConstraint.check_violation(orders, patients, rule)
        assert len(violations) == 0, "患者不存在时不应该检测到违规"


class TestDurationConstraint:
    """测试疗程约束"""

    def test_create_constraint_function(self):
        """测试疗程约束函数创建"""
        rule = DurationRule(
            rule_id="DUR001",
            description="某镇痛药连续使用超过7天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001", "D002"],
            max_days=7,
            cumulative=False,
            require_approval=True
        )

        constraint_func = DurationConstraint.create_constraint(rule)
        assert callable(constraint_func)

        # 测试约束函数：使用天数<=7 -> 满足
        result = constraint_func(5)
        assert result is True, "使用5天应该满足约束"

        # 测试约束函数：使用天数>7 -> 违规
        result = constraint_func(8)
        assert result is False, "使用8天应该违反约束"

    def test_calculate_days_between(self):
        """测试天数计算"""
        # 同一天内
        days = DurationConstraint._calculate_days_between(
            "2024-01-15 10:00:00", "2024-01-15 15:00:00"
        )
        assert 0 < days < 1, "同一天内应该小于1天"

        # 跨越多天
        days = DurationConstraint._calculate_days_between(
            "2024-01-15 10:00:00", "2024-01-20 10:00:00"
        )
        assert 4.5 < days < 5.5, "跨越5天"

    def test_calculate_cumulative_days(self):
        """测试累计天数计算"""
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-16 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-17 10:00:00"
            ),
        ]
        days = DurationConstraint._calculate_cumulative_days(orders)
        assert days == 3.0, "首次到末次跨越3天（15-17号），累计3天"

    def test_calculate_continuous_days_single_order(self):
        """测试单条医嘱的连续天数"""
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
        ]
        days = DurationConstraint._calculate_continuous_days(orders)
        assert days == 1.0, "单条医嘱连续天数为1"

    def test_calculate_continuous_days_within_gap(self):
        """测试连续天数 - 间隔小于2天不断开"""
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-16 10:00:00"  # 间隔1天
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-17 10:00:00"  # 间隔1天
            ),
        ]
        days = DurationConstraint._calculate_continuous_days(orders)
        assert 2.5 <= days <= 3.5, "连续间隔小于2天不断开，跨越约3天"

    def test_calculate_continuous_days_with_break(self):
        """测试连续天数 - 间隔大于等于2天则断开"""
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-16 10:00:00"  # 间隔1天
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-18 10:00:00"  # 间隔2天，断开！
            ),
            Order(
                order_id="ORD004", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试药品", dosage=100, unit="mg",
                order_time="2024-01-19 10:00:00"  # 间隔1天
            ),
        ]
        days = DurationConstraint._calculate_continuous_days(orders)
        # 第一段：1月15-16日（约2天），第二段：1月18-19日（约2天），取最大值
        assert 1.5 <= days <= 2.5, "间隔2天断开，应取最大连续段（约2天）"

    def test_check_violation_cumulative_mode(self):
        """测试累计模式违规检测 - 存在违规"""
        rule = DurationRule(
            rule_id="DUR001",
            description="某镇痛药累计使用超过14天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=14,
            cumulative=True,  # 累计模式
            require_approval=True
        )

        # 创建测试医嘱：从1月1日到1月20日，累计20天
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-10 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-20 10:00:00"
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)

        assert len(violations) == 1, "应该检测到1条违规（累计20天 > 14天）"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "DUR001"
        assert violation.violation_type == "duration"
        assert violation.drug_code == "D001"

    def test_check_violation_continuous_mode(self):
        """测试连续模式违规检测 - 存在违规"""
        rule = DurationRule(
            rule_id="DUR002",
            description="某镇痛药连续使用超过7天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=7,
            cumulative=False,  # 连续模式
            require_approval=True
        )

        # 创建测试医嘱：连续使用8天（间隔1天，不断开）
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-02 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-03 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD004", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-04 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD005", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-05 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD006", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-06 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD007", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-07 10:00:00"  # 间隔1天，不断开
            ),
            Order(
                order_id="ORD008", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-08 10:00:00"  # 跨越8天(1月1-8号)，超期
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)

        assert len(violations) == 1, "应该检测到1条违规（连续使用超过7天）"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.rule_id == "DUR002"

    def test_check_violation_no_violation_cumulative(self):
        """测试累计模式 - 无违规（累计天数在限制内）"""
        rule = DurationRule(
            rule_id="DUR001",
            description="某镇痛药累计使用超过14天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=14,
            cumulative=True,
            require_approval=True
        )

        # 创建测试医嘱：1月1日到1月10日，累计10天
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-05 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-10 10:00:00"
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "累计10天未超过14天，不应检测到违规"

    def test_check_violation_no_violation_continuous_with_break(self):
        """测试连续模式 - 无违规（连续段被间隔断开）"""
        rule = DurationRule(
            rule_id="DUR002",
            description="某镇痛药连续使用超过7天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=7,
            cumulative=False,
            require_approval=True
        )

        # 第一段：1月1-3日（3天），断开，1月10日重新开始
        # 第二段：1月10-14日（5天），总计都未超过7天
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-03 10:00:00"
            ),
            # 断开：1月4日到1月9日无医嘱（超过2天）
            Order(
                order_id="ORD004", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-10 10:00:00"
            ),
            Order(
                order_id="ORD005", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-11 10:00:00"
            ),
            Order(
                order_id="ORD006", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-12 10:00:00"
            ),
            Order(
                order_id="ORD007", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-13 10:00:00"
            ),
            Order(
                order_id="ORD008", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-14 10:00:00"
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "连续段被断开，各段均未超过7天，不应检测到违规"

    def test_check_violation_drug_not_in_rule(self):
        """测试药品不在规则列表中"""
        rule = DurationRule(
            rule_id="DUR001",
            description="测试规则",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=7,
            cumulative=False,
            require_approval=True
        )

        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D999",  # 不在规则药品列表中
                drug_name="其他药品",
                dosage=100, unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "药品不在规则列表中不应该检测到违规"

    def test_check_violation_multiple_patients(self):
        """测试多患者独立计算"""
        rule = DurationRule(
            rule_id="DUR001",
            description="某镇痛药连续使用超过7天需额外审批",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_days=7,
            cumulative=False,
            require_approval=True
        )

        # 患者P001：连续使用9天（1月1-9日，每日一次） -> 违规
        # 患者P002：连续使用5天（1月1-5日，每日一次） -> 不违规
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-03 10:00:00"
            ),
            Order(
                order_id="ORD004", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-04 10:00:00"
            ),
            Order(
                order_id="ORD005", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-05 10:00:00"
            ),
            Order(
                order_id="ORD006", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-06 10:00:00"
            ),
            Order(
                order_id="ORD007", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-07 10:00:00"
            ),
            Order(
                order_id="ORD008", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-08 10:00:00"
            ),
            Order(
                order_id="ORD009", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-09 10:00:00"  # 跨越9天(1月1-9日)，超期
            ),
            Order(
                order_id="ORD010", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD011", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD012", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-03 10:00:00"
            ),
            Order(
                order_id="ORD013", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-04 10:00:00"
            ),
            Order(
                order_id="ORD014", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="测试镇痛药", dosage=100, unit="mg",
                order_time="2024-01-05 10:00:00"  # 跨越5天(1月1-5日)，不超期
            ),
        ]

        violations = DurationConstraint.check_violation(orders, rule)
        assert len(violations) == 1, "应该只检测到P001的1条违规"
        assert violations[0].patient_id == "P001"


class TestDosageConstraint:
    """测试剂量约束"""

    def test_create_constraint_function(self):
        """测试剂量约束函数创建"""
        rule = DosageRule(
            rule_id="DOS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001", "D002"],
            max_dosage_per_time=100,
            dosage_unit="mg"
        )

        constraint_func = DosageConstraint.create_constraint(rule)
        assert callable(constraint_func)

        # 测试约束函数：剂量<=100 -> 满足
        result = constraint_func(50)
        assert result is True, "剂量50应该满足约束"

        # 测试约束函数：剂量>100 -> 违规
        result = constraint_func(150)
        assert result is False, "剂量150应该违反约束"

    def test_check_violation_with_violation(self):
        """测试剂量违规检测 - 存在违规（超剂量）"""
        rule = DosageRule(
            rule_id="DOS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_dosage_per_time=100,
            dosage_unit="mg"
        )

        # 创建测试医嘱：单次剂量150mg（超量）
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=150,  # 超过100mg上限
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = DosageConstraint.check_violation(orders, rule)

        assert len(violations) == 1, "应该检测到1条违规"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "DOS001"
        assert violation.violation_type == "dosage"
        assert violation.drug_code == "D001"
        assert violation.actual_value == "150mg"
        assert violation.expected_value == "最大100mg"

    def test_check_violation_no_violation(self):
        """测试剂量违规检测 - 无违规（剂量在限制内）"""
        rule = DosageRule(
            rule_id="DOS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_dosage_per_time=100,
            dosage_unit="mg"
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=80,  # 在限制内
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = DosageConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "剂量在限制内不应该检测到违规"

    def test_check_violation_drug_not_in_rule(self):
        """测试药品不在规则列表中"""
        rule = DosageRule(
            rule_id="DOS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_dosage_per_time=100,
            dosage_unit="mg"
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D999",  # 不在规则药品列表中
                drug_name="其他药品",
                dosage=200,
                unit="mg",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = DosageConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "药品不在规则列表中不应该检测到违规"

    def test_check_violation_multiple_orders(self):
        """测试多条医嘱的剂量违规检测"""
        rule = DosageRule(
            rule_id="DOS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_dosage_per_time=100,
            dosage_unit="mg"
        )

        # 多条医嘱：ORD001超量、ORD002正常
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=150,  # 超量
                unit="mg",
                order_time="2024-01-15 10:00:00"
            ),
            Order(
                order_id="ORD002",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=80,  # 正常
                unit="mg",
                order_time="2024-01-15 11:00:00"
            )
        ]

        violations = DosageConstraint.check_violation(orders, rule)
        assert len(violations) == 1, "应该只检测到1条违规（ORD001超量）"
        assert violations[0].order_id == "ORD001"


class TestQuantityLimitConstraint:
    """测试数量上限约束"""

    def test_create_constraint_function(self):
        """测试数量上限约束函数创建"""
        rule = QuantityLimitRule(
            rule_id="QL001",
            description="某药品单次用量不得超过3支，累计不得超过10支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001", "D002"],
            max_quantity_per_time=3,
            max_quantity_total=10,
            quantity_unit="支",
            period_days=7
        )

        constraint_func = QuantityLimitConstraint.create_constraint(rule)
        assert callable(constraint_func)

        # 测试约束函数：数量<=3 -> 满足（单次）
        result = constraint_func(2)
        assert result is True, "数量2应该满足约束"

        # 测试约束函数：数量>3 -> 违规（单次）
        result = constraint_func(5)
        assert result is False, "数量5应该违反单次约束"

    def test_check_violation_single_dose(self):
        """测试数量上限违规检测 - 单次超量"""
        rule = QuantityLimitRule(
            rule_id="QL001",
            description="某药品单次用量不得超过3支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=3,
            max_quantity_total=None,  # 不限制总量
            quantity_unit="支",
            period_days=None
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=5,  # 单次5支，超过3支上限
                unit="支",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)

        assert len(violations) == 1, "应该检测到1条违规"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "QL001"
        assert violation.violation_type == "quantity_limit"
        assert violation.drug_code == "D001"
        assert violation.actual_value == "单次5支"
        assert violation.expected_value == "单次最大3支"

    def test_check_violation_cumulative(self):
        """测试数量上限违规检测 - 累计超量"""
        rule = QuantityLimitRule(
            rule_id="QL002",
            description="某药品累计用量不得超过10支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=None,
            max_quantity_total=10,
            quantity_unit="支",
            period_days=30
        )

        # 创建测试医嘱：多次使用，累计12支（超过10支上限）
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=4,
                unit="支",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=4,
                unit="支",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD003",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=4,
                unit="支",
                order_time="2024-01-03 10:00:00"
            ),
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)

        assert len(violations) == 1, "应该检测到1条累计超量违规"
        violation = violations[0]
        assert violation.patient_id == "P001"
        assert violation.order_id == "ORD001"
        assert violation.rule_id == "QL002"
        assert violation.violation_type == "quantity_limit"
        assert violation.actual_value == "累计12支"
        assert violation.expected_value == "累计最大10支"

    def test_check_violation_no_violation_single(self):
        """测试数量上限违规检测 - 无违规（单次在限制内）"""
        rule = QuantityLimitRule(
            rule_id="QL001",
            description="某药品单次用量不得超过3支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=3,
            max_quantity_total=None,
            quantity_unit="支",
            period_days=None
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=2,  # 单次2支，在限制内
                unit="支",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "单次用量在限制内不应该检测到违规"

    def test_check_violation_no_violation_cumulative(self):
        """测试数量上限违规检测 - 无违规（累计在限制内）"""
        rule = QuantityLimitRule(
            rule_id="QL002",
            description="某药品累计用量不得超过10支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=None,
            max_quantity_total=10,
            quantity_unit="支",
            period_days=30
        )

        # 累计8支，在限制内
        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=3,
                unit="支",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=3,
                unit="支",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD003",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D001",
                drug_name="某药品",
                dosage=2,
                unit="支",
                order_time="2024-01-03 10:00:00"
            ),
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "累计8支未超过10支，不应该检测到违规"

    def test_check_violation_drug_not_in_rule(self):
        """测试药品不在规则列表中"""
        rule = QuantityLimitRule(
            rule_id="QL001",
            description="某药品单次用量不得超过3支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=3,
            max_quantity_total=None,
            quantity_unit="支",
            period_days=None
        )

        orders = [
            Order(
                order_id="ORD001",
                patient_id="P001",
                doctor_id="DOC001",
                dept_id="DEPT001",
                drug_code="D999",  # 不在规则药品列表中
                drug_name="其他药品",
                dosage=10,
                unit="支",
                order_time="2024-01-15 10:00:00"
            )
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)
        assert len(violations) == 0, "药品不在规则列表中不应该检测到违规"

    def test_check_violation_multiple_patients(self):
        """测试多患者独立计算"""
        rule = QuantityLimitRule(
            rule_id="QL002",
            description="某药品累计用量不得超过10支",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_quantity_per_time=None,
            max_quantity_total=10,
            quantity_unit="支",
            period_days=30
        )

        # 患者P001：累计12支 -> 违规
        # 患者P002：累计6支 -> 不违规
        orders = [
            Order(
                order_id="ORD001", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=4, unit="支",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD002", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=4, unit="支",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD003", patient_id="P001", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=4, unit="支",
                order_time="2024-01-03 10:00:00"  # 累计12支，违规
            ),
            Order(
                order_id="ORD004", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=2, unit="支",
                order_time="2024-01-01 10:00:00"
            ),
            Order(
                order_id="ORD005", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=2, unit="支",
                order_time="2024-01-02 10:00:00"
            ),
            Order(
                order_id="ORD006", patient_id="P002", doctor_id="DOC001", dept_id="DEPT001",
                drug_code="D001", drug_name="某药品", dosage=2, unit="支",
                order_time="2024-01-03 10:00:00"  # 累计6支，不违规
            ),
        ]

        violations = QuantityLimitConstraint.check_violation(orders, rule)
        assert len(violations) == 1, "应该只检测到P001的1条违规"
        assert violations[0].patient_id == "P001"
