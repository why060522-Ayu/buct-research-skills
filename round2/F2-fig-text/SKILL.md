---
name: figure-text-bilingual
description: Fix misspelled or non-standard labels in an SVG figure and produce Chinese, English or bilingual versions from a supplied correction table, changing only the target labels. Use when a case asks for label correction or bilingual layout in scientific figures.
---

# 科研图稿文字修正与中英双语排版

## 何时使用

案例给出原图（SVG）与一份已确认的对照表（错字→正确写法，或中文/英文成对），要求按指定语言版本改写图中标签，同时保留其余图形、颜色与指示关系。

## 一条命令

```bash
python scripts/run_case.py --input /input --output /app/output
```

## 产出

| 文件 | 内容 |
|---|---|
| `figure_fixed.svg` | 改写后的图稿，文本仍是可编辑的 `<text>/<tspan>` |
| `figure_fixed.png` | 由改写后的 SVG 渲染的预览，不是第二套画法 |
| `label_check.csv` | 逐条核对表：原文 → 目标 → 是否命中 → 字号变化 |
| `result.json` | 语言版本、改动清单、自检、来源哈希 |

## 处理规则

- **只改对照表里有的标签**：匹配先做规范化（全半角、大小写、空白、`μ/u`、`−/-`），命中才替换；未命中的节点数量写进结果，作为"没误伤"的证据。
- **语言版本优先取配置**：`target_language`（zh/en/both）优先于提问语言。任务用中文提问但案例要求英文时，输出英文。
- **长标签先换行再缩字号**：双语按主行/副行两段 `<tspan>`（`dy=1.15em`）排布；宽度超框时按 0.5pt 步长缩到最小 4pt，并记录缩前缩后字号。
- **不改科学限定语**：只替换给定的目标文本，不顺带改写术语或删限定词。

## 自检

改写后重新解析 SVG，确认文本节点数量与改写前一致（证明没有增删标签）；渲染 PNG 失败时标记该检查项不通过，不谎报"已渲染"；对照表一条都没命中时状态记为 `partial`，提示核对标签写法。

## 失败处置

| 情况 | 行为 |
|---|---|
| 没有 SVG，只有位图 | `status=no_inputs`，说明位图无法做可编辑文本改写 |
| 对照表缺失 | 仍输出原图副本，`partial`，不臆造正确写法 |
| 渲染器缺失 | 仍交付 SVG，PNG 检查项判失败并写明原因 |

## 边界

- 不做科学术语翻译，只用给定对照表；不因提示语言擅自切换输出语言。
- 不重绘图形、不改配色与坐标、不动非目标文本节点。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
