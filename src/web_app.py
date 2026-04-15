"""医保拒付规则CSP验证器 - Flask Web应用

提供Web界面用于：
- 首页：系统介绍和快速入口
- 验证页：上传医嘱CSV并返回Ledger结果
- 规则管理页：展示已加载规则列表
"""

import os
import sys
import json
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import pandas as pd
import io

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.validator import Validator
from src.ledger_formatter import LedgerFormatter
from src.consistency_checker import ConsistencyChecker
from src.rule_loader import RuleLoader
from src.models import Order, Patient

app = Flask(__name__,
            static_folder=os.path.join(os.path.dirname(__file__), "..", "static"),
            template_folder=os.path.join(os.path.dirname(__file__), "..", "templates"))

# 配置
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 最大16MB
app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "..", "data", "uploads")
app.config["RULES_FOLDER"] = os.path.join(os.path.dirname(__file__), "..", "data", "rules")

# 确保上传目录存在
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# 全局验证器实例
_validator = None
_formatter = None


def get_validator():
    """获取或创建验证器实例"""
    global _validator, _formatter
    if _validator is None:
        _validator = Validator(app.config["RULES_FOLDER"])
        try:
            _validator.load_rules(app.config["RULES_FOLDER"])
        except:
            pass  # 规则目录可能为空
    if _formatter is None:
        _formatter = LedgerFormatter()
    return _validator, _formatter


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ["csv", "xlsx"]


@app.route("/")
def index():
    """首页"""
    validator, _ = get_validator()
    rule_count = validator.get_rule_count() if validator else 0
    rule_stats = validator.get_rule_count_by_type() if validator else {}

    # Mock近期违规统计
    mock_stats = {
        "total_violations": 156,
        "by_type": {"mutual_exclusion": 45, "indication": 38, "duration": 32, "dosage": 28, "quantity_limit": 13},
        "by_severity": {"critical": 12, "high": 34, "medium": 78, "low": 32}
    }

    return render_template("index.html",
                           rule_count=rule_count,
                           rule_stats=rule_stats,
                           stats=mock_stats)


@app.route("/validate", methods=["GET", "POST"])
def validate_page():
    """验证上传页"""
    if request.method == "GET":
        return render_template("validate.html")

    # 处理文件上传
    if "file" not in request.files:
        return jsonify({"success": False, "error": "未上传文件"})

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"success": False, "error": "未选择文件"})

    if not allowed_file(file.filename):
        return jsonify({"success": False, "error": "不支持的文件格式，请上传CSV或XLSX文件"})

    try:
        # 保存上传文件
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)

        # 加载数据
        validator, formatter = get_validator()

        # 读取CSV
        df = pd.read_csv(filepath)
        orders = []
        patients_dict = {}

        for _, row in df.iterrows():
            patient_id = str(row.get("patient_id", ""))
            if patient_id not in patients_dict:
                patients_dict[patient_id] = Patient(
                    patient_id=patient_id,
                    age=int(row.get("age", 0)) if pd.notna(row.get("age")) else 0,
                    gender=str(row.get("gender", "未知")),
                    admission_date=str(row.get("admission_date", "")),
                    discharge_date=str(row.get("discharge_date", "")) if pd.notna(row.get("discharge_date")) else None,
                    diagnosis_codes=str(row.get("diagnosis_codes", "")).split(";") if pd.notna(row.get("diagnosis_codes")) else [],
                    drg_code=str(row.get("drg_code", "")) if pd.notna(row.get("drg_code")) else None
                )

            order = Order(
                order_id=str(row.get("order_id", "")),
                patient_id=patient_id,
                doctor_id=str(row.get("doctor_id", "")),
                dept_id=str(row.get("dept_id", "")),
                drug_code=str(row.get("drug_code", "")),
                drug_name=str(row.get("drug_name", "")),
                dosage=float(row.get("dosage", 0)) if pd.notna(row.get("dosage")) else 0,
                unit=str(row.get("unit", "")),
                order_time=str(row.get("order_time", "")),
                diagnosis_codes=str(row.get("diagnosis_codes", "")).split(";") if pd.notna(row.get("diagnosis_codes")) else []
            )
            orders.append(order)

        validator.load_orders(orders)
        validator.load_patients(patients_dict)

        # 执行验证
        result = validator.validate_orders()

        # 格式化结果
        formatter.cache_orders(orders)
        ledger_df = formatter.to_dataframe(result.violations)

        # 获取摘要
        summary = formatter.get_summary(result.violations)

        # 按科室统计
        dept_summary = formatter.get_dept_summary(result.violations).to_dict(orient="records")

        # 按规则类型统计
        rule_type_summary = formatter.get_rule_type_summary(result.violations).to_dict(orient="records")

        # 返回JSON结果
        return jsonify({
            "success": True,
            "summary": summary,
            "dept_summary": dept_summary,
            "rule_type_summary": rule_type_summary,
            "ledger": ledger_df.to_dict(orient="records")
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/rules")
def rules_page():
    """规则管理页"""
    validator, _ = get_validator()
    rule_count = validator.get_rule_count() if validator else 0
    rule_stats = validator.get_rule_count_by_type() if validator else {}

    # 获取规则列表
    rules = []
    if validator:
        for rule in validator.rules:
            rules.append({
                "rule_id": rule.rule_id,
                "rule_type": rule.rule_type.value if rule.rule_type else "",
                "description": rule.description,
                "severity": rule.severity.value if rule.severity else "",
                "effective_date": rule.effective_date
            })

    return render_template("rules.html",
                           rule_count=rule_count,
                           rule_stats=rule_stats,
                           rules=rules)


@app.route("/api/validate", methods=["POST"])
def api_validate():
    """API: JSON格式验证接口"""
    try:
        data = request.get_json()
        if not data or "orders" not in data:
            return jsonify({"success": False, "error": "缺少orders字段"})

        validator, formatter = get_validator()

        # 解析医嘱数据
        orders = []
        patients_dict = {}

        for order_data in data["orders"]:
            patient_id = str(order_data.get("patient_id", ""))
            if patient_id not in patients_dict:
                patients_dict[patient_id] = Patient(
                    patient_id=patient_id,
                    age=int(order_data.get("age", 0)),
                    gender=str(order_data.get("gender", "未知")),
                    admission_date=str(order_data.get("admission_date", "")),
                    discharge_date=order_data.get("discharge_date"),
                    diagnosis_codes=order_data.get("diagnosis_codes", []),
                    drg_code=order_data.get("drg_code")
                )

            order = Order(
                order_id=str(order_data.get("order_id", "")),
                patient_id=patient_id,
                doctor_id=str(order_data.get("doctor_id", "")),
                dept_id=str(order_data.get("dept_id", "")),
                drug_code=str(order_data.get("drug_code", "")),
                drug_name=str(order_data.get("drug_name", "")),
                dosage=float(order_data.get("dosage", 0)),
                unit=str(order_data.get("unit", "")),
                order_time=str(order_data.get("order_time", "")),
                diagnosis_codes=order_data.get("diagnosis_codes", [])
            )
            orders.append(order)

        validator.load_orders(orders)
        validator.load_patients(patients_dict)

        # 执行验证
        result = validator.validate_orders()

        # 格式化
        formatter.cache_orders(orders)
        summary = formatter.get_summary(result.violations)

        return jsonify({
            "success": True,
            "data": {
                "summary": summary,
                "violations": [v.to_dict() for v in result.violations]
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/violations", methods=["GET"])
def api_violations():
    """API: 获取违规Ledger"""
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))
        rule_type = request.args.get("rule_type")
        severity = request.args.get("severity")

        validator, formatter = get_validator()

        if not validator or not validator._orders:
            return jsonify({
                "success": True,
                "data": {
                    "violations": [],
                    "total": 0,
                    "page": page,
                    "per_page": per_page
                }
            })

        result = validator.validate_orders()
        formatter.cache_orders(validator._orders)

        # 过滤
        filtered = result.violations
        if rule_type:
            filtered = [v for v in filtered if v.violation_type == rule_type]
        if severity:
            filtered = [v for v in filtered if v.severity == severity]

        # 分页
        total = len(filtered)
        start = (page - 1) * per_page
        end = start + per_page
        page_violations = filtered[start:end]

        return jsonify({
            "success": True,
            "data": {
                "violations": [v.to_dict() for v in page_violations],
                "total": total,
                "page": page,
                "per_page": per_page
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/rules", methods=["GET"])
def api_rules():
    """API: 获取规则列表"""
    try:
        validator, _ = get_validator()

        rules = []
        if validator:
            for rule in validator.rules:
                rules.append({
                    "rule_id": rule.rule_id,
                    "rule_type": rule.rule_type.value if rule.rule_type else "",
                    "description": rule.description,
                    "severity": rule.severity.value if rule.severity else "",
                    "effective_date": rule.effective_date
                })

        return jsonify({
            "success": True,
            "data": {
                "rules": rules,
                "total": len(rules)
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.route("/api/consistency", methods=["POST"])
def api_consistency():
    """API: 一致性检测"""
    try:
        data = request.get_json()
        rules_data = data.get("rules", [])

        # 解析规则
        from src.models import DenialRule
        rules = [DenialRule.from_dict(r) for r in rules_data]

        checker = ConsistencyChecker()
        checker.load_rules(rules)
        conflicts = checker.detect_conflicts()

        return jsonify({
            "success": True,
            "data": {
                "conflicts": [c.to_dict() for c in conflicts],
                "total": len(conflicts),
                "summary": checker.get_conflict_summary()
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


@app.errorhandler(404)
def not_found(e):
    """404错误处理"""
    return jsonify({"success": False, "error": "页面不存在"}), 404


@app.errorhandler(500)
def internal_error(e):
    """500错误处理"""
    return jsonify({"success": False, "error": "服务器内部错误"}), 500


if __name__ == "__main__":
    print("启动医保拒付规则CSP验证器 Web应用...")
    print("访问 http://127.0.0.1:5000/ 查看系统")
    app.run(debug=True, host="127.0.0.1", port=5000)