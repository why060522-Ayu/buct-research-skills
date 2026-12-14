# 最小调用示例（示意）

输入：`paper.pdf` + 指定模板 `template.pptx`

```bash
python scripts/run_case.py --input . --output ./out
```

示意输出：`deck.pptx`、`layout_usage.csv`（每页版式是否来自模板）、`template_layouts.csv`、`result.json`。

说明：示例仅展示调用与产物，正式运行以案例输入为准。
