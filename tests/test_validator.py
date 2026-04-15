"""Validator模块测试"""

import pytest
from datetime import datetime
from src.models import (
    MutualExclusionRule,
    IndicationRule,
    DurationRule,
    DosageRule,
    QuantityLimitRule,
    Order,
    Patient,
    Severity,
    RuleType,
)
from src.validator import Validator, ValidationResult


class TestValidationResult:
    """ValidationResult测试"""

    def test_add_violation(self):
        """测试添加单个违规结果"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        v = ViolationResult(
            patient_id="P001",
            order_id="O001",
            rule_id="R001",
            violation_type="mutual_exclusion",
            description="测试违规",
            severity="high",
            drug_code="D001",
        )
        result.add_violation(v)
        assert len(result.violations) == 1

    def test_add_violations(self):
        """测试批量添加违规结果"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        violations = [
            ViolationResult(
                patient_id=f"P{i:03d}",
                order_id=f"O{i:03d}",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="测试违规",
                severity="high",
            )
            for i in range(5)
        ]
        result.add_violations(violations)
        assert len(result.violations) == 5

    def test_get_violations_by_rule_type(self):
        """测试按规则类型获取违规"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        violations = [
            ViolationResult(
                patient_id="P001",
                order_id="O001",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="互斥违规",
                severity="high",
            ),
            ViolationResult(
                patient_id="P002",
                order_id="O002",
                rule_id="R002",
                violation_type="indication",
                description="适应症违规",
                severity="medium",
            ),
        ]
        result.add_violations(violations)

        by_type = result.get_violations_by_rule_type()
        assert "mutual_exclusion" in by_type
        assert "indication" in by_type
        assert len(by_type["mutual_exclusion"]) == 1
        assert len(by_type["indication"]) == 1

    def test_get_violations_by_severity(self):
        """测试按严重程度获取违规"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        violations = [
            ViolationResult(
                patient_id="P001",
                order_id="O001",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="高严重",
                severity="high",
            ),
            ViolationResult(
                patient_id="P002",
                order_id="O002",
                rule_id="R002",
                violation_type="indication",
                description="中严重",
                severity="medium",
            ),
        ]
        result.add_violations(violations)

        by_severity = result.get_violations_by_severity()
        assert "high" in by_severity
        assert "medium" in by_severity
        assert len(by_severity["high"]) == 1
        assert len(by_severity["medium"]) == 1

    def test_get_summary(self):
        """测试获取验证摘要"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        violations = [
            ViolationResult(
                patient_id="P001",
                order_id="O001",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="测试",
                severity="high",
            ),
            ViolationResult(
                patient_id="P001",
                order_id="O002",
                rule_id="R002",
                violation_type="indication",
                description="测试",
                severity="medium",
            ),
            ViolationResult(
                patient_id="P002",
                order_id="O003",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="测试",
                severity="high",
            ),
        ]
        result.add_violations(violations)

        summary = result.get_summary()
        assert summary["total_violations"] == 3
        assert summary["by_rule_type"]["mutual_exclusion"] == 2
        assert summary["by_rule_type"]["indication"] == 1
        assert summary["unique_patients"] == 2
        assert summary["unique_orders"] == 3

    def test_to_dataframe(self):
        """测试转换为DataFrame"""
        result = ValidationResult()
        from src.csp_engine import ViolationResult

        violations = [
            ViolationResult(
                patient_id="P001",
                order_id="O001",
                rule_id="R001",
                violation_type="mutual_exclusion",
                description="测试",
                severity="high",
            )
        ]
        result.add_violations(violations)

        df = result.to_dataframe()
        assert len(df) == 1
        assert "patient_id" in df.columns
        assert "order_id" in df.columns
        assert "rule_id" in df.columns

    def test_empty_result(self):
        """测试空结果"""
        result = ValidationResult()
        assert len(result.violations) == 0

        df = result.to_dataframe()
        assert len(df) == 0

        summary = result.get_summary()
        assert summary["total_violations"] == 0


class TestValidator:
    """Validator测试"""

    @pytest.fixture
    def sample_patients(self):
        """示例患者数据"""
        return {
            "P001": Patient(
                patient_id="P001",
                age=65,
                gender="M",
                admission_date="2024-01-01",
                discharge_date="2024-01-10",
                diagnosis_codes=["D001", "D002"],  # D001在互斥列表中
            ),
            "P002": Patient(
                patient_id="P002",
                age=45,
                gender="F",
                admission_date="2024-01-05",
                discharge_date="2024-01-15",
                diagnosis_codes=["D003"],  # 不在互斥列表中
            ),
            "P003": Patient(
                patient_id="P003",
                age=70,
                gender="M",
                admission_date="2024-01-01",
                discharge_date="2024-01-20",
                diagnosis_codes=["D010"],  # 不在适应症允许列表中
            ),
        }

    @pytest.fixture
    def sample_orders(self):
        """示例医嘱数据"""
        return [
            Order(
                order_id="O001",
                patient_id="P001",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG001",  # 在互斥药品列表中
                drug_name="测试药品A",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-05 09:00:00",
                diagnosis_codes=["D001"],
            ),
            Order(
                order_id="O002",
                patient_id="P002",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG001",
                drug_name="测试药品A",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-06 09:00:00",
                diagnosis_codes=["D003"],
            ),
            Order(
                order_id="O003",
                patient_id="P003",
                doctor_id="DOC02",
                dept_id="DEPT02",
                drug_code="DRUG002",  # 在适应症规则列表中
                drug_name="测试药品B",
                dosage=20.0,
                unit="mg",
                order_time="2024-01-10 09:00:00",
                diagnosis_codes=["D010"],
            ),
            Order(
                order_id="O004",
                patient_id="P001",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG003",  # 超剂量
                drug_name="测试药品C",
                dosage=200.0,  # 超过max_dosage_per_time=100.0
                unit="mg",
                order_time="2024-01-08 09:00:00",
                diagnosis_codes=["D001"],
            ),
        ]

    def test_validator_init(self):
        """测试验证器初始化"""
        validator = Validator()
        assert validator.rules_dir is None
        assert len(validator.rules) == 0

        validator = Validator(rules_dir="/path/to/rules")
        assert validator.rules_dir == "/path/to/rules"

    def test_load_rules_without_directory(self, tmp_path):
        """测试未指定规则目录时抛出异常"""
        validator = Validator()
        with pytest.raises(ValueError, match="未指定规则目录"):
            validator.load_rules()

    def test_load_rules_empty_directory(self, tmp_path):
        """测试空规则目录"""
        # 创建空目录
        rules_dir = tmp_path / "rules"
        rules_dir.mkdir()

        validator = Validator()
        count = validator.load_rules(str(rules_dir))
        assert count == 0

    def test_load_orders(self):
        """测试加载医嘱数据"""
        validator = Validator()
        orders = [
            Order(
                order_id="O001",
                patient_id="P001",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG001",
                drug_name="测试药品",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-01 09:00:00",
            )
        ]
        count = validator.load_orders(orders)
        assert count == 1
        assert len(validator._orders) == 1

    def test_load_patients(self, sample_patients):
        """测试加载患者数据"""
        validator = Validator()
        validator.load_patients(sample_patients)
        assert len(validator._patients) == 3
        assert "P001" in validator._patients
        assert "P002" in validator._patients

    def test_validate_mutual_exclusion_violation(self, sample_patients, sample_orders):
        """测试互斥规则违规检测"""
        rule = MutualExclusionRule(
            rule_id="ME001",
            description="DRUG001与D001诊断互斥",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["DRUG001"],
            diagnosis_codes=["D001"],
            reason="药品与诊断互斥",
        )

        validator = Validator()
        validator.load_patients(sample_patients)
        validator.rules = [rule]
        validator._build_rules_index()

        result = validator.validate_orders(sample_orders, sample_patients)

        # P001有O001（DRUG001+D001诊断），应触发互斥违规
        mutual_violations = [
            v for v in result.violations if v.violation_type == "mutual_exclusion"
        ]
        assert len(mutual_violations) >= 1

    def test_validate_no_violation(self, sample_patients):
        """测试无违规情况"""
        # 只有P002，诊断D003不在任何互斥列表中
        orders = [
            Order(
                order_id="O002",
                patient_id="P002",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG001",
                drug_name="测试药品A",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-06 09:00:00",
                diagnosis_codes=["D003"],
            )
        ]

        rule = MutualExclusionRule(
            rule_id="ME001",
            description="DRUG001与D001诊断互斥",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["DRUG001"],
            diagnosis_codes=["D001"],
            reason="药品与诊断互斥",
        )

        validator = Validator()
        validator.load_patients(sample_patients)

        # 直接添加规则并验证
        validator.rules = [rule]
        validator._build_rules_index()

        result = validator.validate_orders(orders, sample_patients)

        # P002诊断D003不在互斥列表中，不应有违规
        mutual_violations = [
            v for v in result.violations if v.violation_type == "mutual_exclusion"
        ]
        assert len(mutual_violations) == 0

    def test_validate_dosage_violation(self, sample_patients):
        """测试剂量规则违规检测"""
        orders = [
            Order(
                order_id="O004",
                patient_id="P001",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG003",
                drug_name="测试药品C",
                dosage=200.0,  # 超过限制
                unit="mg",
                order_time="2024-01-08 09:00:00",
            )
        ]

        rule = DosageRule(
            rule_id="DOS001",
            description="DRUG003单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["DRUG003"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
        )

        validator = Validator()
        validator.rules = [rule]
        validator._build_rules_index()
        validator.load_patients(sample_patients)

        result = validator.validate_orders(orders, sample_patients)

        dosage_violations = [
            v for v in result.violations if v.violation_type == "dosage"
        ]
        assert len(dosage_violations) >= 1
        assert dosage_violations[0].actual_value == "200.0mg"

    def test_validate_indication_violation(self, sample_patients):
        """测试适应症规则违规检测"""
        orders = [
            Order(
                order_id="O003",
                patient_id="P003",
                doctor_id="DOC02",
                dept_id="DEPT02",
                drug_code="DRUG002",
                drug_name="测试药品B",
                dosage=20.0,
                unit="mg",
                order_time="2024-01-10 09:00:00",
            )
        ]

        rule = IndicationRule(
            rule_id="IND001",
            description="DRUG002仅限于D020/D021诊断",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["DRUG002"],
            allowed_diagnosis_codes=["D020", "D021"],
        )

        validator = Validator()
        validator.rules = [rule]
        validator._build_rules_index()
        validator.load_patients(sample_patients)

        result = validator.validate_orders(orders, sample_patients)

        indication_violations = [
            v for v in result.violations if v.violation_type == "indication"
        ]
        assert len(indication_violations) >= 1

    def test_validate_duration_violation(self):
        """测试疗程规则违规检测"""
        # 创建跨多天的医嘱
        orders = [
            Order(
                order_id="O101",
                patient_id="P100",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG004",
                drug_name="测试药品D",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-01 09:00:00",
            ),
            Order(
                order_id="O102",
                patient_id="P100",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG004",
                drug_name="测试药品D",
                dosage=10.0,
                unit="mg",
                order_time="2024-01-10 09:00:00",  # 间隔9天，会断开连续
            ),
        ]

        rule = DurationRule(
            rule_id="DUR001",
            description="DRUG004连续使用不得超过7天",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["DRUG004"],
            max_days=7,
            cumulative=False,  # 连续计算
        )

        validator = Validator()
        validator.rules = [rule]
        validator._build_rules_index()

        result = validator.validate_orders(orders, {})

        # 每段只有1天，不应超疗程
        duration_violations = [
            v for v in result.violations if v.violation_type == "duration"
        ]
        assert len(duration_violations) == 0

    def test_get_violations(self, sample_patients):
        """测试get_violations方法"""
        orders = [
            Order(
                order_id="O004",
                patient_id="P001",
                doctor_id="DOC01",
                dept_id="DEPT01",
                drug_code="DRUG003",
                drug_name="测试药品C",
                dosage=200.0,
                unit="mg",
                order_time="2024-01-08 09:00:00",
            )
        ]

        rule = DosageRule(
            rule_id="DOS001",
            description="DRUG003单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["DRUG003"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
        )

        validator = Validator()
        validator.rules = [rule]
        validator._build_rules_index()
        validator.load_patients(sample_patients)

        violations = validator.get_violations(orders, sample_patients)
        assert len(violations) >= 1

    def test_get_rule_count(self):
        """测试获取规则数量"""
        validator = Validator()
        validator.rules = [
            MutualExclusionRule(
                rule_id="ME001",
                description="测试",
                severity=Severity.MEDIUM,
                effective_date="2024-01-01",
                drug_codes=[],
                diagnosis_codes=[],
            )
        ]
        assert validator.get_rule_count() == 1

    def test_get_rule_count_by_type(self):
        """测试按类型获取规则数量"""
        validator = Validator()
        validator.rules = [
            MutualExclusionRule(
                rule_id="ME001",
                description="测试",
                severity=Severity.MEDIUM,
                effective_date="2024-01-01",
                drug_codes=[],
                diagnosis_codes=[],
            ),
            DosageRule(
                rule_id="DOS001",
                description="测试",
                severity=Severity.MEDIUM,
                effective_date="2024-01-01",
                drug_codes=[],
                max_dosage_per_time=100.0,
                dosage_unit="mg",
            ),
        ]
        validator._build_rules_index()

        counts = validator.get_rule_count_by_type()
        assert counts["mutual_exclusion"] == 1
        assert counts["dosage"] == 1
