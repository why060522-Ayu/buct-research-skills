# 最小调用示例（示意）

输入：`figure.svg` + 对照表 `corrections.json`

```json
{"target_language":"both","corrections":[{"wrong":"Tempreture","correct":{"zh":"温度","en":"Temperature"}}]}
```

```bash
python scripts/run_case.py --input . --output ./out
```

示意输出：`figure_fixed.svg`（两行 tspan）、`label_check.csv`（原文→目标→是否命中）、`result.json`。

说明：示例只演示字段与调用方式，不是正式案例结果。
