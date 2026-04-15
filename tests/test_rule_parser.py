"""rule_parser.py 单元测试"""
import pytest
import json
import os
import tempfile
from src.models import (
    MutualExclusionRule, IndicationRule, DurationRule,
    DosageRule, QuantityLimitRule, RuleType, Severity
)
from src.rule_parser import (
    MutualExclusionParser, IndicationParser, DurationParser,
    DosageParser, QuantityLimitParser, RuleParser
)


class TestMutualExclusionParser:
    """测试互斥规则解析器"""

    def test_parse_valid_rule(self):
        """测试解析有效互斥规则"""
        parser = MutualExclusionParser()
        data = {
            "rule_id": "ME001",
            "rule_type": "mutual_exclusion",
            "description": "重组人血小板生成素注射液与血栓性血小板减少性紫癜互斥",
            "severity": "high",
            "effective_date": "2024-01-01",
            "drug_codes": ["XP001", "XP002"],
            "diagnosis_codes": ["D69.301"],
            "reason": "药品说明书明确禁忌"
        }
        rule = parser.parse(data)
        assert isinstance(rule, MutualExclusionRule)
        assert rule.rule_id == "ME001"
        assert rule.drug_codes == ["XP001", "XP002"]
        assert rule.diagnosis_codes == ["D69.301"]
        assert rule.severity == Severity.HIGH

    def test_parse_rule_with_minimal_fields(self):
        """测试解析最少字段互斥规则"""
        parser = MutualExclusionParser()
        data = {
            "rule_id": "ME002",
            "drug_codes": ["D001"],
            "diagnosis_codes": ["D002"]
        }
        rule = parser.parse(data)
        assert rule.rule_id == "ME002"
        assert rule.drug_codes == ["D001"]
        assert rule.description == ""

    def test_parse_rule_severity_lowercase(self):
        """测试小写severity解析"""
        parser = MutualExclusionParser()
        data = {
            "rule_id": "ME003",
            "severity": "critical",
            "drug_codes": [],
            "diagnosis_codes": []
        }
        rule = parser.parse(data)
        assert rule.severity == Severity.CRITICAL

    def test_round_trip(self):
        """测试序列化/反序列化往返"""
        parser = MutualExclusionParser()
        data = {
            "rule_id": "ME001",
            "rule_type": "mutual_exclusion",
            "description": "测试互斥",
            "severity": "high",
            "effective_date": "2024-01-01",
            "drug_codes": ["D001", "D002"],
            "diagnosis_codes": ["D003"],
            "reason": "测试原因"
        }
        rule = parser.parse(data)
        d = rule.to_dict()

        # 重新解析
        rule2 = parser.parse(d)
        assert rule2.rule_id == rule.rule_id
        assert rule2.drug_codes == rule.drug_codes
        assert rule2.diagnosis_codes == rule.diagnosis_codes


class TestMutualExclusionParserFileIO:
    """测试互斥规则解析器文件IO"""

    def test_from_file_and_to_file(self):
        """测试从文件加载和保存到文件"""
        rules_data = {
            "rules": [
                {
                    "rule_id": "ME001",
                    "rule_type": "mutual_exclusion",
                    "description": "规则1",
                    "severity": "high",
                    "effective_date": "2024-01-01",
                    "drug_codes": ["D001"],
                    "diagnosis_codes": ["D002"],
                    "reason": "原因1"
                },
                {
                    "rule_id": "ME002",
                    "rule_type": "mutual_exclusion",
                    "description": "规则2",
                    "severity": "medium",
                    "effective_date": "2024-01-01",
                    "drug_codes": ["D003"],
                    "diagnosis_codes": ["D004"],
                    "reason": "原因2"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(rules_data, f)
            temp_path = f.name

        try:
            parser = MutualExclusionParser()
            rules = parser.from_file(temp_path)

            assert len(rules) == 2
            assert rules[0].rule_id == "ME001"
            assert rules[1].rule_id == "ME002"
            assert isinstance(rules[0], MutualExclusionRule)

            # 测试 to_file
            with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f2:
                temp_output = f2.name

            try:
                parser.to_file(temp_output, rules)
                # 重新读取验证
                parser2 = MutualExclusionParser()
                rules2 = parser2.from_file(temp_output)
                assert len(rules2) == 2
                assert rules2[0].rule_id == "ME001"
            finally:
                os.unlink(temp_output)
        finally:
            os.unlink(temp_path)

    def test_from_file_not_found(self):
        """测试文件不存在时抛出异常"""
        parser = MutualExclusionParser()
        with pytest.raises(FileNotFoundError):
            parser.from_file("/nonexistent/path/rules.json")


class TestIndicationParser:
    """测试适应症规则解析器"""

    def test_parse_valid_rule(self):
        """测试解析有效适应症规则"""
        parser = IndicationParser()
        data = {
            "rule_id": "IN001",
            "rule_type": "indication",
            "description": "抗菌药物使用限制",
            "severity": "medium",
            "effective_date": "2024-01-01",
            "drug_codes": ["K001"],
            "allowed_diagnosis_codes": ["J69.001"],
            "required_test_results": ["病原学检查阳性"],
            "reason": "抗菌药物管理"
        }
        rule = parser.parse(data)
        assert isinstance(rule, IndicationRule)
        assert rule.rule_id == "IN001"
        assert rule.allowed_diagnosis_codes == ["J69.001"]
        assert rule.required_test_results == ["病原学检查阳性"]


class TestDurationParser:
    """测试疗程规则解析器"""

    def test_parse_valid_rule(self):
        """测试解析有效疗程规则"""
        parser = DurationParser()
        data = {
            "rule_id": "DU001",
            "rule_type": "duration",
            "description": "镇痛药疗程限制",
            "severity": "medium",
            "effective_date": "2024-01-01",
            "drug_codes": ["T001"],
            "max_days": 7,
            "cumulative": False,
            "require_approval": True,
            "approval_dept": "疼痛科",
            "reason": "镇痛药安全管理"
        }
        rule = parser.parse(data)
        assert isinstance(rule, DurationRule)
        assert rule.rule_id == "DU001"
        assert rule.max_days == 7
        assert rule.cumulative is False
        assert rule.require_approval is True


class TestDosageParser:
    """测试剂量规则解析器"""

    def test_parse_valid_rule(self):
        """测试解析有效剂量规则"""
        parser = DosageParser()
        data = {
            "rule_id": "DS001",
            "rule_type": "dosage",
            "description": "剂量上限",
            "severity": "high",
            "effective_date": "2024-01-01",
            "drug_codes": ["D001"],
            "max_dosage_per_time": 100.0,
            "dosage_unit": "mg",
            "reason": "安全剂量"
        }
        rule = parser.parse(data)
        assert isinstance(rule, DosageRule)
        assert rule.max_dosage_per_time == 100.0
        assert rule.dosage_unit == "mg"


class TestQuantityLimitParser:
    """测试数量上限规则解析器"""

    def test_parse_valid_rule(self):
        """测试解析有效数量上限规则"""
        parser = QuantityLimitParser()
        data = {
            "rule_id": "QL001",
            "rule_type": "quantity_limit",
            "description": "处方数量限制",
            "severity": "medium",
            "effective_date": "2024-01-01",
            "drug_codes": ["P001"],
            "max_quantity_per_time": 30.0,
            "max_quantity_total": 90.0,
            "quantity_unit": "片",
            "period_days": 30,
            "reason": "处方管理"
        }
        rule = parser.parse(data)
        assert isinstance(rule, QuantityLimitRule)
        assert rule.max_quantity_per_time == 30.0
        assert rule.max_quantity_total == 90.0
        assert rule.period_days == 30


class TestRuleParserBase:
    """测试规则解析器基类"""

    def test_get_rules_after_from_file(self):
        """测试从文件加载后获取规则列表"""
        rules_data = {
            "rules": [
                {
                    "rule_id": "ME001",
                    "rule_type": "mutual_exclusion",
                    "drug_codes": ["D001"],
                    "diagnosis_codes": ["D002"]
                }
            ]
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(rules_data, f)
            temp_path = f.name

        try:
            parser = MutualExclusionParser()
            parser.from_file(temp_path)
            rules = parser.get_rules()
            assert len(rules) == 1
            assert rules[0].rule_id == "ME001"
        finally:
            os.unlink(temp_path)

    def test_abstract_class(self):
        """测试 RuleParser 是抽象基类"""
        with pytest.raises(TypeError):
            RuleParser()
