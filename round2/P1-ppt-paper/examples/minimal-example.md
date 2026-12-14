# 最小调用示例（示意）

输入：`paper.pdf`（三页）+ `template.pptx`

```bash
python scripts/run_case.py --input . --output ./out --max-slides 8
```

示意输出：`deck.pptx`（8 页，每页有备注）、`evidence_map.csv`（页↔来源↔主张）、`result.json`（页数/备注覆盖/越界审计）。

说明：示例仅展示接口与产物结构。
