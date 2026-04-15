"""Ledger格式化器模块

将违规结果输出为表格化Ledger（CSV/Excel兼容）。
包含按科室/医生/规则类型的聚合统计。
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import pandas as pd

from src.csp_engine import ViolationResult
from src.models import Order


@dataclass
class LedgerEntry:
    """Ledger条目（格式化后的违规记录）"""
    patient_id: str
    dept: str
    doctor: str
    order_id: str
    rule_id: str
    violation_type: str
    severity: str
    estimated_amount: float
    violation_description: str


class LedgerFormatter:
    """Ledger格式化器

    将违规结果转换为表格化Ledger格式，支持CSV/Excel导出。
    包含按科室/医生/规则类型的聚合统计。
    """

    # 严重程度与预估扣款金额的映射（单位：元）
    # 这是基于常见医保拒付案例的估算值
    SEVERITY_AMOUNT_MAP = {
        "low": 50.0,
        "medium": 200.0,
        "high": 500.0,
        "critical": 1000.0,
    }

    def __init__(self):
        """初始化格式化器"""
        self._orders_cache: Dict[str, Order] = {}
        self._dept_cache: Dict[str, str] = {}
        self._doctor_cache: Dict[str, str] = {}

    def cache_orders(self, orders: List[Order]) -> None:
        """缓存医嘱数据用于关联查询

        Args:
            orders: 医嘱列表
        """
        for order in orders:
            self._orders_cache[order.order_id] = order
            self._dept_cache[order.order_id] = order.dept_id
            self._doctor_cache[order.order_id] = order.doctor_id

    def _get_dept(self, order_id: str) -> str:
        """获取科室信息"""
        return self._dept_cache.get(order_id, "未知科室")

    def _get_doctor(self, order_id: str) -> str:
        """获取医生信息"""
        return self._doctor_cache.get(order_id, "未知医生")

    def _estimate_amount(self, severity: str) -> float:
        """根据严重程度估算扣款金额

        Args:
            severity: 严重程度

        Returns:
            估算扣款金额（元）
        """
        return self.SEVERITY_AMOUNT_MAP.get(severity, 200.0)

    def format_violation(self, violation: ViolationResult) -> LedgerEntry:
        """格式化单条违规记录

        Args:
            violation: 违规结果

        Returns:
            LedgerEntry格式化条目
        """
        return LedgerEntry(
            patient_id=violation.patient_id,
            dept=self._get_dept(violation.order_id),
            doctor=self._get_doctor(violation.order_id),
            order_id=violation.order_id,
            rule_id=violation.rule_id,
            violation_type=violation.violation_type,
            severity=violation.severity,
            estimated_amount=self._estimate_amount(violation.severity),
            violation_description=violation.description,
        )

    def format_violations(self, violations: List[ViolationResult]) -> List[LedgerEntry]:
        """格式化多条违规记录

        Args:
            violations: 违规结果列表

        Returns:
            LedgerEntry列表
        """
        return [self.format_violation(v) for v in violations]

    def to_dataframe(self, violations: List[ViolationResult]) -> pd.DataFrame:
        """将违规结果转为pandas DataFrame

        Args:
            violations: 违规结果列表

        Returns:
            包含违规记录的DataFrame
        """
        if not violations:
            return pd.DataFrame(columns=[
                "患者ID", "科室", "医生", "医嘱ID", "规则ID",
                "违规类型", "严重程度", "预估扣款金额", "违规描述"
            ])

        entries = self.format_violations(violations)

        data = []
        for entry in entries:
            data.append({
                "患者ID": entry.patient_id,
                "科室": entry.dept,
                "医生": entry.doctor,
                "医嘱ID": entry.order_id,
                "规则ID": entry.rule_id,
                "违规类型": entry.violation_type,
                "严重程度": entry.severity,
                "预估扣款金额": entry.estimated_amount,
                "违规描述": entry.violation_description,
            })

        df = pd.DataFrame(data)

        # 按严重程度排序（critical > high > medium > low）
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        df["_severity_order"] = df["严重程度"].map(severity_order).fillna(4)
        df = df.sort_values("_severity_order").drop(columns=["_severity_order"])
        df = df.reset_index(drop=True)

        return df

    def to_csv(
        self,
        violations: List[ViolationResult],
        output_path: str,
        encoding: str = "utf-8-sig"
    ) -> None:
        """导出违规Ledger为CSV文件

        Args:
            violations: 违规结果列表
            output_path: 输出文件路径
            encoding: 文件编码（默认utf-8-sig，兼容Excel中文）
        """
        df = self.to_dataframe(violations)
        df.to_csv(output_path, index=False, encoding=encoding)

    def to_excel(
        self,
        violations: List[ViolationResult],
        output_path: str,
        sheet_name: str = "违规Ledger"
    ) -> None:
        """导出违规Ledger为Excel文件

        Args:
            violations: 违规结果列表
            output_path: 输出文件路径
            sheet_name: 工作表名称
        """
        df = self.to_dataframe(violations)

        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)

            # 获取工作表以调整列宽
            worksheet = writer.sheets[sheet_name]

            # 自动调整列宽
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter

                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass

                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width

    def get_summary(
        self,
        violations: List[ViolationResult]
    ) -> Dict[str, Any]:
        """获取违规Ledger摘要统计

        Args:
            violations: 违规结果列表

        Returns:
            包含统计信息的字典
        """
        if not violations:
            return {
                "总违规数": 0,
                "按规则类型": {},
                "按严重程度": {},
                "按科室": {},
                "预估总扣款": 0.0,
            }

        df = self.to_dataframe(violations)

        # 按规则类型统计
        by_rule_type = df["违规类型"].value_counts().to_dict()

        # 按严重程度统计
        by_severity = df["严重程度"].value_counts().to_dict()

        # 按科室统计
        by_dept = df["科室"].value_counts().to_dict()

        # 预估总扣款
        total_amount = df["预估扣款金额"].sum()

        return {
            "总违规数": len(violations),
            "按规则类型": by_rule_type,
            "按严重程度": by_severity,
            "按科室": by_dept,
            "预估总扣款": total_amount,
        }

    def get_dept_summary(
        self,
        violations: List[ViolationResult]
    ) -> pd.DataFrame:
        """获取按科室汇总的违规统计

        Args:
            violations: 违规结果列表

        Returns:
            科室违规统计DataFrame
        """
        if not violations:
            return pd.DataFrame(columns=["科室", "违规数", "预估扣款金额", "主要违规类型"])

        df = self.to_dataframe(violations)

        dept_stats = df.groupby("科室").agg(
            违规数=("患者ID", "count"),
            预估扣款金额=("预估扣款金额", "sum"),
            主要违规类型=("违规类型", lambda x: x.value_counts().index[0] if len(x) > 0 else "无")
        ).reset_index()

        dept_stats = dept_stats.sort_values("预估扣款金额", ascending=False)

        return dept_stats

    def get_rule_type_summary(
        self,
        violations: List[ViolationResult]
    ) -> pd.DataFrame:
        """获取按规则类型汇总的违规统计

        Args:
            violations: 违规结果列表

        Returns:
            规则类型违规统计DataFrame
        """
        if not violations:
            return pd.DataFrame(columns=["规则类型", "违规数", "预估扣款金额"])

        df = self.to_dataframe(violations)

        rule_stats = df.groupby("违规类型").agg(
            违规数=("患者ID", "count"),
            预估扣款金额=("预估扣款金额", "sum"),
        ).reset_index()

        rule_stats.columns = ["规则类型", "违规数", "预估扣款金额"]
        rule_stats = rule_stats.sort_values("预估扣款金额", ascending=False)

        return rule_stats