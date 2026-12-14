# 最小调用示例（示意）

输入：`fig1.svg`、`fig2.svg`（同类对象，字体与配色不同）

```bash
python scripts/run_case.py --input . --output ./out
```

示意输出：`fig1_unified.svg`、`fig2_unified.svg`、`style.json`（字体栈/字号阶梯/线宽 token/色板）、`assets.csv`（元素→token）。

说明：示例仅展示接口与产物，正式运行以案例输入为准。
