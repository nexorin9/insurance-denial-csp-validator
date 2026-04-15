"""models.py 单元测试"""
import pytest
import json
from src.models import (
    MutualExclusionRule, IndicationRule, DurationRule,
    DosageRule, QuantityLimitRule, Order, BillingItem, Patient,
    RuleType, Severity
)


class TestRuleSerialization:
    """测试规则序列化/反序列化"""

    def test_mutual_exclusion_rule_to_dict(self):
        rule = MutualExclusionRule(
            rule_id="ME001",
            rule_type=RuleType.MUTUAL_EXCLUSION,
            description="重组人血小板生成素注射液与血栓性血小板减少性紫癜互斥",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["XP001", "XP002"],
            diagnosis_codes=["D69.301"],
            reason="药品说明书明确禁忌"
        )
        d = rule.to_dict()
        assert d["rule_id"] == "ME001"
        assert d["rule_type"] == "mutual_exclusion"
        assert d["drug_codes"] == ["XP001", "XP002"]
        assert d["diagnosis_codes"] == ["D69.301"]

    def test_mutual_exclusion_rule_from_dict(self):
        data = {
            "rule_id": "ME001",
            "rule_type": "mutual_exclusion",
            "description": "测试互斥规则",
            "severity": "high",
            "effective_date": "2024-01-01",
            "drug_codes": ["D001"],
            "diagnosis_codes": ["D002"],
            "reason": "测试原因"
        }
        rule = MutualExclusionRule.from_dict(data)
        assert rule.rule_id == "ME001"
        assert rule.drug_codes == ["D001"]

    def test_indication_rule_round_trip(self):
        rule = IndicationRule(
            rule_id="IN001",
            description="某抗菌药物仅限于敏感菌感染",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["K001"],
            allowed_diagnosis_codes=["J69.001"],
            required_test_results=["病原学检查阳性"],
            reason="抗菌药物使用管理规定"
        )
        d = rule.to_dict()
        rule2 = IndicationRule.from_dict(d)
        assert rule2.rule_id == rule.rule_id
        assert rule2.drug_codes == rule.drug_codes

    def test_duration_rule_round_trip(self):
        rule = DurationRule(
            rule_id="DU001",
            description="某镇痛药连续使用超过7天需额外审批",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["T001"],
            max_days=7,
            cumulative=False,
            require_approval=True,
            approval_dept="疼痛科",
            reason="镇痛药物使用安全管理"
        )
        d = rule.to_dict()
        rule2 = DurationRule.from_dict(d)
        assert rule2.max_days == 7
        assert rule2.cumulative is False

    def test_dosage_rule_round_trip(self):
        rule = DosageRule(
            rule_id="DS001",
            description="某药品单次剂量不得超过100mg",
            severity=Severity.HIGH,
            effective_date="2024-01-01",
            drug_codes=["D001"],
            max_dosage_per_time=100.0,
            dosage_unit="mg",
            reason="安全剂量限制"
        )
        d = rule.to_dict()
        rule2 = DosageRule.from_dict(d)
        assert rule2.max_dosage_per_time == 100.0

    def test_quantity_limit_rule_round_trip(self):
        rule = QuantityLimitRule(
            rule_id="QL001",
            description="某药品每次处方不超过30片",
            severity=Severity.MEDIUM,
            effective_date="2024-01-01",
            drug_codes=["P001"],
            max_quantity_per_time=30.0,
            quantity_unit="片",
            period_days=30,
            reason="处方限量管理"
        )
        d = rule.to_dict()
        rule2 = QuantityLimitRule.from_dict(d)
        assert rule2.max_quantity_per_time == 30.0
        assert rule2.period_days == 30

    def test_denial_rule_from_dict_polymorphic(self):
        """测试从字典根据rule_type自动识别子类型"""
        data1 = {
            "rule_id": "ME001", "rule_type": "mutual_exclusion",
            "description": "test", "severity": "high",
            "effective_date": "2024-01-01",
            "drug_codes": [], "diagnosis_codes": []
        }
        rule1 = MutualExclusionRule.from_dict(data1)
        assert isinstance(rule1, MutualExclusionRule)

        data2 = {
            "rule_id": "IN001", "rule_type": "indication",
            "description": "test", "severity": "medium",
            "effective_date": "2024-01-01",
            "drug_codes": [], "allowed_diagnosis_codes": [],
            "required_test_results": []
        }
        rule2 = IndicationRule.from_dict(data2)
        assert isinstance(rule2, IndicationRule)


class TestDataModels:
    """测试医嘱/计费/患者数据模型"""

    def test_order_round_trip(self):
        order = Order(
            order_id="ORD001", patient_id="P001", doctor_id="D001",
            dept_id="DEPT01", drug_code="D001", drug_name="测试药品",
            dosage=100.0, unit="mg", order_time="2024-01-15 10:00:00",
            diagnosis_codes=["J69.001"]
        )
        d = order.to_dict()
        order2 = Order.from_dict(d)
        assert order2.order_id == "ORD001"
        assert order2.dosage == 100.0

    def test_billing_item_round_trip(self):
        billing = BillingItem(
            billing_id="B001", patient_id="P001", item_code="I001",
            item_name="检查费", quantity=1.0, unit_price=100.0,
            amount=100.0, billing_time="2024-01-15 10:05:00"
        )
        d = billing.to_dict()
        billing2 = BillingItem.from_dict(d)
        assert billing2.amount == 100.0

    def test_patient_round_trip(self):
        patient = Patient(
            patient_id="P001", age=65, gender="男",
            admission_date="2024-01-10", discharge_date="2024-01-20",
            diagnosis_codes=["J69.001", "E11.901"],
            drg_code="FR39"
        )
        d = patient.to_dict()
        patient2 = Patient.from_dict(d)
        assert patient2.drg_code == "FR39"
        assert len(patient2.diagnosis_codes) == 2


class TestRuleTypeEnum:
    """测试规则类型枚举"""

    def test_rule_type_values(self):
        assert RuleType.MUTUAL_EXCLUSION.value == "mutual_exclusion"
        assert RuleType.INDICATION.value == "indication"
        assert RuleType.DURATION.value == "duration"
        assert RuleType.DOSAGE.value == "dosage"
        assert RuleType.QUANTITY_LIMIT.value == "quantity_limit"


class TestSeverityEnum:
    """测试严重程度枚举"""

    def test_severity_values(self):
        assert Severity.LOW.value == "low"
        assert Severity.MEDIUM.value == "medium"
        assert Severity.HIGH.value == "high"
        assert Severity.CRITICAL.value == "critical"
