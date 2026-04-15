# 医保拒付规则 CSP 验证器

**Insurance Denial CSP Validator** —— 将医保拒付规则建模为 CSP 约束，批量验证 HIS 医嘱/计费数据，输出 Ledger 式违规清单供医保办整改。纯规则引擎，无 LLM 幻觉风险。

## 30 秒 Demo 故事线

> 信息科小王最近头疼：医保飞检一来，动辄追回几十万。手工翻病历查违规，效率低、容易漏。
>
> 导入医嘱 CSV，点一下「验证」，3 秒出 Ledger——哪条医嘱违反了哪条规则、涉及哪个科室、预估扣款多少，清清楚楚。科室整改有据可查，申诉材料一键导出。
>
> **原来查违规，可以这么快。**

## 核心功能

- **CSP 约束引擎**：将互斥诊断、限定适应症、超疗程、剂量上限、数量上限等拒付规则统一建模为约束满足问题
- **Ledger 式违规清单**：输出结构化 CSV/Excel，包含患者、科室、医生、规则、金额等字段
- **规则一致性检测**：自动发现规则库内部的逻辑冲突
- **CLI + Web 双入口**：命令行批量处理，或用浏览器上传文件

## 技术架构

```
insurance-denial-csp-validator/
├── src/
│   ├── models.py          # 规则与数据模型
│   ├── rule_parser.py     # 规则解析器
│   ├── rule_loader.py     # 规则批量加载
│   ├── csp_engine.py      # CSP 约束引擎
│   ├── consistency_checker.py  # 规则一致性检测
│   ├── validator.py       # 验证主程序
│   ├── ledger_formatter.py # 输出格式化
│   ├── main.py            # CLI 入口
│   └── web_app.py         # Flask Web
├── data/
│   ├── rules/              # 拒付规则 JSON
│   └── sample_*.csv       # 示例数据
├── templates/             # Flask 模板
└── static/                # CSS/JS
```

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### CLI 使用

```bash
# 批量验证医嘱
python -m src.main validate \
  --input data/sample_orders.csv \
  --rules-dir data/rules/ \
  --output violations.csv \
  --verbose

# 检查规则一致性
python -m src.main check-rules --rules-dir data/rules/
```

### Web 使用

```bash
python -m src.web_app
# 浏览器访问 http://127.0.0.1:5000/
```

上传医嘱 CSV 文件，自动生成违规 Ledger，支持按科室/规则类型筛选和导出。

## 规则类型

| 类型 | 说明 |
|------|------|
| MutualExclusion | 药品 A + 诊断 B 不可同时出现 |
| Indication | 药品 A 仅限于诊断 X 且需满足某检查结果 |
| Duration | 药品使用天数超限需额外审批 |
| Dosage | 单次剂量上限 |
| QuantityLimit | 累计数量上限 |

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
