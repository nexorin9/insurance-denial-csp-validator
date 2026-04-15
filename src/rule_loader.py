"""统一规则加载器

提供从目录批量加载所有类型拒付规则的功能：
- 自动扫描目录中的规则文件
- 自动识别规则类型并分发到对应解析器
- 支持获取按类型过滤的规则
"""

import os
import json
import glob
from typing import List, Dict, Any, Optional

from src.models import (
    DenialRule,
    RuleType,
)
from src.rule_parser import (
    RuleParser,
    MutualExclusionParser,
    IndicationParser,
    DurationParser,
    DosageParser,
    QuantityLimitParser,
)


class RuleLoader:
    """统一规则加载器

    从指定目录批量加载所有类型的拒付规则文件。
    支持自动识别规则类型并分发到对应解析器。
    """

    # 规则类型与文件命名模式的映射
    RULE_TYPE_PATTERNS = {
        "mutual_exclusion": ["*mutual*exclusion*.json", "*互斥*.json", "*mutex*.json"],
        "indication": ["*indication*.json", "*适应症*.json", "*indication*rule*.json"],
        "duration": ["*duration*.json", "*疗程*.json", "*duration*rule*.json"],
        "dosage": ["*dosage*.json", "*剂量*.json", "*dosage*rule*.json"],
        "quantity_limit": ["*quantity*limit*.json", "*数量*.json", "*quantity*rule*.json"],
    }

    # 规则类型与解析器的映射
    RULE_TYPE_PARSERS = {
        RuleType.MUTUAL_EXCLUSION: MutualExclusionParser,
        RuleType.INDICATION: IndicationParser,
        RuleType.DURATION: DurationParser,
        RuleType.DOSAGE: DosageParser,
        RuleType.QUANTITY_LIMIT: QuantityLimitParser,
    }

    def __init__(self, rules_dir: Optional[str] = None):
        """初始化规则加载器

        Args:
            rules_dir: 规则文件目录路径，默认为 None
        """
        self.rules_dir = rules_dir
        self._rules: List[DenialRule] = []
        self._rules_by_type: Dict[RuleType, List[DenialRule]] = {}
        self._parsers: Dict[RuleType, RuleParser] = {
            rt: parser_class() for rt, parser_class in self.RULE_TYPE_PARSERS.items()
        }

    def scan_directory(self, rules_dir: str) -> List[str]:
        """扫描目录中的所有规则文件

        Args:
            rules_dir: 规则目录路径

        Returns:
            找到的规则文件路径列表
        """
        if not os.path.exists(rules_dir):
            raise FileNotFoundError(f"规则目录不存在: {rules_dir}")

        if not os.path.isdir(rules_dir):
            raise NotADirectoryError(f"路径不是目录: {rules_dir}")

        rule_files = []
        for pattern in ["*.json", "*.JSON"]:
            search_pattern = os.path.join(rules_dir, "**", pattern)
            matched_files = glob.glob(search_pattern, recursive=True)
            rule_files.extend(matched_files)

        # 去重
        rule_files = list(set(rule_files))
        rule_files.sort()

        return rule_files

    def _detect_rule_type(self, file_path: str, data: Dict[str, Any]) -> Optional[RuleType]:
        """从文件内容检测规则类型

        Args:
            file_path: 文件路径（用于日志）
            data: JSON 文件内容

        Returns:
            检测到的规则类型，若无法检测则返回 None
        """
        rules = data.get("rules", [])
        if not rules:
            return None

        # 从第一条规则推断类型
        first_rule = rules[0]
        rule_type_str = first_rule.get("rule_type", "")

        # 尝试从 rule_type 字段识别
        if rule_type_str:
            try:
                return RuleType(rule_type_str)
            except ValueError:
                pass

        # 尝试从文件名字符串推断
        file_name_lower = file_path.lower()
        for rt_name, patterns in self.RULE_TYPE_PATTERNS.items():
            for pattern in patterns:
                pattern_lower = pattern.replace("*", "").lower()
                if pattern_lower in file_name_lower:
                    try:
                        return RuleType[rt_name.upper()]
                    except KeyError:
                        pass

        return None

    def _load_single_file(self, file_path: str) -> List[DenialRule]:
        """加载单个规则文件

        Args:
            file_path: 规则文件路径

        Returns:
            解析后的规则列表
        """
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        rule_type = self._detect_rule_type(file_path, data)

        if rule_type is None:
            raise ValueError(f"无法识别规则文件类型: {file_path}")

        parser = self._parsers.get(rule_type)
        if parser is None:
            raise ValueError(f"未找到对应解析器，规则类型: {rule_type}")

        rules = parser.from_file(file_path)
        return rules

    def load_all(self, rules_dir: Optional[str] = None) -> List[DenialRule]:
        """加载目录中的所有规则文件

        Args:
            rules_dir: 规则目录路径，若为 None 则使用初始化时指定的目录

        Returns:
            所有加载的规则列表
        """
        target_dir = rules_dir or self.rules_dir
        if target_dir is None:
            raise ValueError("未指定规则目录")

        rule_files = self.scan_directory(target_dir)

        all_rules = []
        for file_path in rule_files:
            try:
                rules = self._load_single_file(file_path)
                all_rules.extend(rules)
            except Exception as e:
                # 记录加载失败的文件，继续处理其他文件
                print(f"警告: 加载规则文件失败 {file_path}: {e}")

        self._rules = all_rules
        self._build_rules_by_type()
        return all_rules

    def _build_rules_by_type(self) -> None:
        """按规则类型构建索引"""
        self._rules_by_type = {}
        for rule in self._rules:
            if rule.rule_type not in self._rules_by_type:
                self._rules_by_type[rule.rule_type] = []
            self._rules_by_type[rule.rule_type].append(rule)

    def get_rules_by_type(self, rule_type: RuleType) -> List[DenialRule]:
        """获取指定类型的规则

        Args:
            rule_type: 规则类型

        Returns:
            该类型的所有规则列表
        """
        return self._rules_by_type.get(rule_type, [])

    def get_all_rules(self) -> List[DenialRule]:
        """获取所有已加载的规则

        Returns:
            所有规则列表
        """
        return self._rules

    def get_rule_count(self) -> int:
        """获取已加载的规则总数

        Returns:
            规则总数
        """
        return len(self._rules)

    def get_rule_count_by_type(self) -> Dict[str, int]:
        """获取按类型统计的规则数量

        Returns:
            规则类型到数量的映射
        """
        return {
            rt.value: len(rules)
            for rt, rules in self._rules_by_type.items()
        }

    def clear(self) -> None:
        """清空已加载的规则"""
        self._rules = []
        self._rules_by_type = {}
