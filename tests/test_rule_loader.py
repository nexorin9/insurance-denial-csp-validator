"""规则加载器测试"""

import os
import json
import tempfile
import shutil
import pytest

from src.rule_loader import RuleLoader
from src.models import RuleType, MutualExclusionRule, IndicationRule, DurationRule, DosageRule, QuantityLimitRule


class TestRuleLoader:
    """测试统一规则加载器"""

    @pytest.fixture
    def temp_rules_dir(self):
        """创建临时规则目录"""
        temp_dir = tempfile.mkdtemp()
        rules_subdir = os.path.join(temp_dir, "rules")
        os.makedirs(rules_subdir)
        yield rules_subdir
        shutil.rmtree(temp_dir)

    def _create_rule_file(self, dir_path: str, filename: str, rules_data: list, rule_type: str):
        """创建规则JSON文件"""
        file_path = os.path.join(dir_path, filename)
        data = {"rules": rules_data}
        for rule in rules_data:
            rule["rule_type"] = rule_type
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return file_path

    def test_scan_directory_empty(self, temp_rules_dir):
        """测试扫描空目录"""
        loader = RuleLoader(temp_rules_dir)
        files = loader.scan_directory(temp_rules_dir)
        assert files == []

    def test_scan_directory_with_files(self, temp_rules_dir):
        """测试扫描包含规则文件的目录"""
        # 创建测试文件
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "mutual_exclusion")

        loader = RuleLoader(temp_rules_dir)
        files = loader.scan_directory(temp_rules_dir)
        assert len(files) == 1
        assert "mutual_exclusion_rules.json" in files[0]

    def test_scan_directory_nested(self, temp_rules_dir):
        """测试扫描嵌套目录"""
        nested_dir = os.path.join(temp_rules_dir, "nested")
        os.makedirs(nested_dir)
        self._create_rule_file(nested_dir, "indication_rules.json", [
            {"rule_id": "IND001", "description": "适应症规则1", "severity": "medium",
             "drug_codes": ["D002"], "allowed_diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "indication")

        loader = RuleLoader(temp_rules_dir)
        files = loader.scan_directory(temp_rules_dir)
        assert len(files) == 1
        assert "indication_rules.json" in files[0]

    def test_load_all_mutual_exclusion_rules(self, temp_rules_dir):
        """测试加载互斥规则"""
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则测试", "severity": "high",
             "drug_codes": ["D001", "D002"], "diagnosis_codes": ["DG001"], "reason": "测试互斥"}
        ], "mutual_exclusion")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert isinstance(rules[0], MutualExclusionRule)
        assert rules[0].rule_id == "ME001"
        assert rules[0].drug_codes == ["D001", "D002"]
        assert rules[0].diagnosis_codes == ["DG001"]

    def test_load_all_indication_rules(self, temp_rules_dir):
        """测试加载适应症规则"""
        self._create_rule_file(temp_rules_dir, "indication_rules.json", [
            {"rule_id": "IND001", "description": "适应症规则测试", "severity": "medium",
             "drug_codes": ["D003"], "allowed_diagnosis_codes": ["DG002", "DG003"],
             "required_test_results": ["TR001"], "reason": "测试适应症"}
        ], "indication")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert isinstance(rules[0], IndicationRule)
        assert rules[0].rule_id == "IND001"
        assert "D003" in rules[0].drug_codes

    def test_load_all_duration_rules(self, temp_rules_dir):
        """测试加载疗程规则"""
        self._create_rule_file(temp_rules_dir, "duration_rules.json", [
            {"rule_id": "DUR001", "description": "疗程规则测试", "severity": "medium",
             "drug_codes": ["D004"], "max_days": 7, "cumulative": False,
             "require_approval": True, "approval_dept": "药剂科", "reason": "测试疗程"}
        ], "duration")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert isinstance(rules[0], DurationRule)
        assert rules[0].rule_id == "DUR001"
        assert rules[0].max_days == 7
        assert rules[0].cumulative is False

    def test_load_all_dosage_rules(self, temp_rules_dir):
        """测试加载剂量规则"""
        self._create_rule_file(temp_rules_dir, "dosage_rules.json", [
            {"rule_id": "DOS001", "description": "剂量规则测试", "severity": "high",
             "drug_codes": ["D005"], "max_dosage_per_time": 100.0,
             "dosage_unit": "mg", "reason": "测试剂量"}
        ], "dosage")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert isinstance(rules[0], DosageRule)
        assert rules[0].rule_id == "DOS001"
        assert rules[0].max_dosage_per_time == 100.0
        assert rules[0].dosage_unit == "mg"

    def test_load_all_quantity_limit_rules(self, temp_rules_dir):
        """测试加载数量上限规则"""
        self._create_rule_file(temp_rules_dir, "quantity_limit_rules.json", [
            {"rule_id": "QL001", "description": "数量限制规则测试", "severity": "medium",
             "drug_codes": ["D006"], "max_quantity_per_time": 10.0,
             "max_quantity_total": 30.0, "quantity_unit": "片",
             "period_days": 30, "reason": "测试数量限制"}
        ], "quantity_limit")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert isinstance(rules[0], QuantityLimitRule)
        assert rules[0].rule_id == "QL001"
        assert rules[0].max_quantity_per_time == 10.0

    def test_load_all_multiple_files(self, temp_rules_dir):
        """测试批量加载多个规则文件"""
        # 创建多个规则文件
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "mutual_exclusion")

        self._create_rule_file(temp_rules_dir, "indication_rules.json", [
            {"rule_id": "IND001", "description": "适应症规则1", "severity": "medium",
             "drug_codes": ["D002"], "allowed_diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "indication")

        self._create_rule_file(temp_rules_dir, "duration_rules.json", [
            {"rule_id": "DUR001", "description": "疗程规则1", "severity": "medium",
             "drug_codes": ["D003"], "max_days": 7, "cumulative": False,
             "require_approval": True, "reason": "测试"}
        ], "duration")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 3
        rule_types = {r.rule_type for r in rules}
        assert RuleType.MUTUAL_EXCLUSION in rule_types
        assert RuleType.INDICATION in rule_types
        assert RuleType.DURATION in rule_types

    def test_get_rules_by_type(self, temp_rules_dir):
        """测试按类型获取规则"""
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"},
            {"rule_id": "ME002", "description": "互斥规则2", "severity": "medium",
             "drug_codes": ["D002"], "diagnosis_codes": ["DG002"], "reason": "测试"}
        ], "mutual_exclusion")

        loader = RuleLoader(temp_rules_dir)
        loader.load_all(temp_rules_dir)

        mutual_rules = loader.get_rules_by_type(RuleType.MUTUAL_EXCLUSION)
        assert len(mutual_rules) == 2

        other_rules = loader.get_rules_by_type(RuleType.INDICATION)
        assert len(other_rules) == 0

    def test_get_rule_count(self, temp_rules_dir):
        """测试获取规则总数"""
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "mutual_exclusion")

        self._create_rule_file(temp_rules_dir, "indication_rules.json", [
            {"rule_id": "IND001", "description": "适应症规则1", "severity": "medium",
             "drug_codes": ["D002"], "allowed_diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "indication")

        loader = RuleLoader(temp_rules_dir)
        loader.load_all(temp_rules_dir)

        assert loader.get_rule_count() == 2

    def test_get_rule_count_by_type(self, temp_rules_dir):
        """测试按类型统计规则数量"""
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"},
            {"rule_id": "ME002", "description": "互斥规则2", "severity": "high",
             "drug_codes": ["D002"], "diagnosis_codes": ["DG002"], "reason": "测试"}
        ], "mutual_exclusion")

        self._create_rule_file(temp_rules_dir, "indication_rules.json", [
            {"rule_id": "IND001", "description": "适应症规则1", "severity": "medium",
             "drug_codes": ["D003"], "allowed_diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "indication")

        loader = RuleLoader(temp_rules_dir)
        loader.load_all(temp_rules_dir)

        count_by_type = loader.get_rule_count_by_type()
        assert count_by_type["mutual_exclusion"] == 2
        assert count_by_type["indication"] == 1

    def test_load_all_with_invalid_file(self, temp_rules_dir):
        """测试加载包含无效文件的目录（应跳过无效文件）"""
        # 创建一个无效的JSON文件
        invalid_file = os.path.join(temp_rules_dir, "invalid.json")
        with open(invalid_file, "w", encoding="utf-8") as f:
            f.write("{ invalid json }")

        # 创建一个有效的规则文件
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "mutual_exclusion")

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        # 应该只加载有效的规则
        assert len(rules) == 1
        assert rules[0].rule_id == "ME001"

    def test_clear(self, temp_rules_dir):
        """测试清空规则"""
        self._create_rule_file(temp_rules_dir, "mutual_exclusion_rules.json", [
            {"rule_id": "ME001", "description": "互斥规则1", "severity": "high",
             "drug_codes": ["D001"], "diagnosis_codes": ["DG001"], "reason": "测试"}
        ], "mutual_exclusion")

        loader = RuleLoader(temp_rules_dir)
        loader.load_all(temp_rules_dir)
        assert loader.get_rule_count() == 1

        loader.clear()
        assert loader.get_rule_count() == 0

    def test_scan_directory_nonexistent(self):
        """测试扫描不存在的目录"""
        loader = RuleLoader()
        with pytest.raises(FileNotFoundError):
            loader.scan_directory("/nonexistent/path")

    def test_detect_rule_type_from_content(self, temp_rules_dir):
        """测试从内容检测规则类型"""
        file_path = os.path.join(temp_rules_dir, "test_rules.json")
        data = {
            "rules": [{
                "rule_id": "TEST001",
                "rule_type": "mutual_exclusion",
                "description": "测试规则",
                "severity": "high",
                "drug_codes": ["D001"],
                "diagnosis_codes": ["DG001"]
            }]
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        loader = RuleLoader(temp_rules_dir)
        rules = loader.load_all(temp_rules_dir)

        assert len(rules) == 1
        assert rules[0].rule_type == RuleType.MUTUAL_EXCLUSION
