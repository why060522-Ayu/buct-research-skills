# 最小调用示例（示意，不是正式案例结果）

输入（`data.csv`，片段）：

```csv
sample_id,group,conc (mg/L),note
S001,Ctrl,12.4,
S002,Low,-999,missing code
S003,High,7.9,未检测
S004,Low,9.1,
```

调用：

```bash
python scripts/run_case.py --input . --output ./out --mode steps
```

示意输出（`result.json` 片段）：

```json
{
 "case_id": "demo-001",
 "status": "ok",
 "outputs": {"cleaned_table": "cleaned.csv", "qc_report": "qc_report.json",
             "rules": "rules.json", "report": "report.md",
             "figure_png": "figures/figure1.png"},
 "checks": [{"id": "row_count_matches_report", "required": 4, "measured": 4, "pass": true}],
 "uncertainty": ["异常值仅标记未剔除"]
}
```

说明：上面的数字仅用于展示接口与字段，正式运行以案例输入为准。
