"""医保拒付规则CSP验证器 - CLI入口

提供命令行接口用于：
- validate: 批量验证医嘱数据
- check-rules: 检查规则库一致性
"""

import sys
import os
import click
from typing import Optional

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.validator import Validator
from src.ledger_formatter import LedgerFormatter
from src.consistency_checker import ConsistencyChecker
from src.rule_loader import RuleLoader
from src.models import Order, Patient, Order
import pandas as pd


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """医保拒付规则CSP验证器

    将医保拒付规则建模为CSP约束，批量验证HIS医嘱/计费数据，
    输出Ledger式违规清单供医保办整改。
    """
    pass


def load_orders_from_csv(csv_path: str) -> tuple:
    """从CSV文件加载医嘱数据

    Args:
        csv_path: CSV文件路径

    Returns:
        (orders_list, patients_dict)
    """
    df = pd.read_csv(csv_path)

    orders = []
    patients_dict = {}

    for _, row in df.iterrows():
        # 创建患者（如果不存在）
        patient_id = str(row.get("patient_id", ""))
        if patient_id not in patients_dict:
            patients_dict[patient_id] = Patient(
                patient_id=patient_id,
                age=int(row.get("age", 0)),
                gender=str(row.get("gender", "未知")),
                admission_date=str(row.get("admission_date", "")),
                discharge_date=str(row.get("discharge_date", "")) if pd.notna(row.get("discharge_date")) else None,
                diagnosis_codes=str(row.get("diagnosis_codes", "")).split(";") if pd.notna(row.get("diagnosis_codes")) else [],
                drg_code=str(row.get("drg_code", "")) if pd.notna(row.get("drg_code")) else None
            )

        # 创建医嘱
        order = Order(
            order_id=str(row.get("order_id", "")),
            patient_id=patient_id,
            doctor_id=str(row.get("doctor_id", "")),
            dept_id=str(row.get("dept_id", "")),
            drug_code=str(row.get("drug_code", "")),
            drug_name=str(row.get("drug_name", "")),
            dosage=float(row.get("dosage", 0)),
            unit=str(row.get("unit", "")),
            order_time=str(row.get("order_time", "")),
            diagnosis_codes=str(row.get("diagnosis_codes", "")).split(";") if pd.notna(row.get("diagnosis_codes")) else []
        )
        orders.append(order)

    return orders, patients_dict


@cli.command("validate")
@click.option("--input", "-i", "input_path", required=True, help="医嘱数据CSV文件路径")
@click.option("--rules-dir", "-r", "rules_dir", required=True, help="规则文件目录路径")
@click.option("--output", "-o", "output_path", default=None, help="输出Ledger文件路径（CSV格式）")
@click.option("--format", "-f", "output_format", type=click.Choice(["csv", "xlsx"]), default="csv", help="输出格式")
@click.option("--verbose", "-v", is_flag=True, help="输出详细日志")
def validate(input_path: str, rules_dir: str, output_path: Optional[str], output_format: str, verbose: bool):
    """批量验证医嘱数据

    从指定规则目录加载拒付规则，验证医嘱CSV文件，输出违规Ledger。
    """
    if verbose:
        click.echo(f"正在加载规则: {rules_dir}")

    # 初始化验证器
    validator = Validator(rules_dir)

    # 加载规则
    try:
        rule_count = validator.load_rules(rules_dir)
        if verbose:
            click.echo(f"已加载 {rule_count} 条规则")
            rule_stats = validator.get_rule_count_by_type()
            for rule_type, count in rule_stats.items():
                click.echo(f"  - {rule_type}: {count}")
    except Exception as e:
        click.echo(f"错误: 加载规则失败 - {e}", err=True)
        sys.exit(1)

    # 加载医嘱数据
    if verbose:
        click.echo(f"正在加载医嘱数据: {input_path}")

    try:
        orders, patients = load_orders_from_csv(input_path)
        validator.load_orders(orders)
        validator.load_patients(patients)
        if verbose:
            click.echo(f"已加载 {len(orders)} 条医嘱，{len(patients)} 名患者")
    except Exception as e:
        click.echo(f"错误: 加载医嘱数据失败 - {e}", err=True)
        sys.exit(1)

    # 执行验证
    if verbose:
        click.echo("正在执行验证...")

    result = validator.validate_orders()

    # 输出摘要
    summary = result.get_summary()
    click.echo("\n" + "=" * 50)
    click.echo("验证完成")
    click.echo("=" * 50)
    click.echo(f"总违规数: {summary['total_violations']}")

    if summary['total_violations'] > 0:
        click.echo("\n按规则类型:")
        for rule_type, count in summary['by_rule_type'].items():
            click.echo(f"  - {rule_type}: {count}")

        click.echo("\n按严重程度:")
        for severity, count in summary['by_severity'].items():
            click.echo(f"  - {severity}: {count}")

        click.echo(f"\n涉及患者数: {summary['unique_patients']}")
        click.echo(f"涉及医嘱数: {summary['unique_orders']}")

    # 格式化并输出Ledger
    if result.violations:
        formatter = LedgerFormatter()
        formatter.cache_orders(orders)

        # 输出到文件
        if output_path:
            if verbose:
                click.echo(f"\n正在导出Ledger到: {output_path}")

            try:
                if output_format == "csv":
                    formatter.to_csv(result.violations, output_path)
                else:
                    formatter.to_excel(result.violations, output_path)
                click.echo(f"Ledger已导出: {output_path}")
            except Exception as e:
                click.echo(f"错误: 导出Ledger失败 - {e}", err=True)
                sys.exit(1)
        elif verbose:
            # 仅verbose模式且无output_path时输出完整Ledger到控制台
            ledger_df = formatter.to_dataframe(result.violations)
            click.echo("\n违规Ledger:")
            click.echo(ledger_df.to_string(index=False))

    if verbose:
        click.echo("\n验证完成!")


@cli.command("check-rules")
@click.option("--rules-dir", "-r", "rules_dir", required=True, help="规则文件目录路径")
@click.option("--output", "-o", "output_path", default=None, help="输出冲突报告文件路径")
@click.option("--verbose", "-v", is_flag=True, help="输出详细日志")
def check_rules(rules_dir: str, output_path: Optional[str], verbose: bool):
    """检查规则库内部一致性

    检测规则间的冲突和矛盾，包括：
    - 适应症规则与互斥规则的冲突
    - 剂量规则之间的冲突
    - 数量上限规则之间的冲突
    - 疗程规则之间的冲突
    """
    if verbose:
        click.echo(f"正在加载规则: {rules_dir}")

    # 加载规则
    rule_loader = RuleLoader(rules_dir)
    try:
        rules = rule_loader.load_all(rules_dir)
        if verbose:
            click.echo(f"已加载 {len(rules)} 条规则")
    except Exception as e:
        click.echo(f"错误: 加载规则失败 - {e}", err=True)
        sys.exit(1)

    # 检测冲突
    if verbose:
        click.echo("正在检测规则冲突...")

    checker = ConsistencyChecker()
    checker.load_rules(rules)
    conflicts = checker.detect_conflicts()

    # 输出结果
    click.echo("\n" + "=" * 50)
    click.echo("规则一致性检测结果")
    click.echo("=" * 50)

    if not conflicts:
        click.echo("未发现规则冲突")
    else:
        summary = checker.get_conflict_summary()
        click.echo(f"发现 {len(conflicts)} 个冲突:")

        for conflict_type, count in summary.items():
            if count > 0:
                click.echo(f"\n{conflict_type}: {count}个")

        if verbose:
            click.echo("\n冲突详情:")
            for i, conflict in enumerate(conflicts, 1):
                click.echo(f"\n[{i}] {conflict.rule_id_1} <-> {conflict.rule_id_2}")
                click.echo(f"    类型: {conflict.conflict_type.value}")
                click.echo(f"    描述: {conflict.description}")
                if conflict.detail:
                    click.echo(f"    详情: {conflict.detail}")
                if conflict.drug_codes:
                    click.echo(f"    涉及药品: {conflict.drug_codes}")

    # 输出到文件
    if output_path:
        if verbose:
            click.echo(f"\n正在导出冲突报告到: {output_path}")

        try:
            import json
            conflict_data = [c.to_dict() for c in conflicts]
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump({
                    "total_conflicts": len(conflicts),
                    "summary": summary,
                    "conflicts": conflict_data
                }, f, ensure_ascii=False, indent=2)
            click.echo(f"冲突报告已导出: {output_path}")
        except Exception as e:
            click.echo(f"错误: 导出冲突报告失败 - {e}", err=True)
            sys.exit(1)

    if verbose:
        click.echo("\n检测完成!")


if __name__ == "__main__":
    cli()