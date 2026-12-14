---
name: figure-series-style
description: Unify fonts, colour tokens and stroke widths across a series of SVG figures, and export a reusable style sheet plus an asset-to-element mapping. Use when a case asks for consistent styling of a figure series while preserving each figure's geometry and scientific content.
---

# 科研系列图的素材与风格统一

## 何时使用

案例给出一组同主题图稿（SVG），要求统一同类对象的画法、图标、配色与字体，并在新增或替换图稿时沿用同一套规则。

## 一条命令

```bash
python scripts/run_case.py --input /input --output /app/output
```

## 产出

| 文件 | 内容 |
|---|---|
| `<原名>_unified.svg` | 统一风格后的图稿，几何与文本内容不变 |
| `<原名>_unified.png` | 由统一后的 SVG 渲染的预览 |
| `style.json` | 可复用样式表：字体栈、字号阶梯、线宽 token、配色 token 与规则 |
| `assets.csv` | 素材—元素映射：每张图每个元素的角色与所用 token，新增图稿照此复用 |
| `result.json` | 几何指纹比对、改动清单、检查项 |

## 处理规则

- **只改表现属性**：`font-family`、`font-size`（仅合并 ±0.5 内的近似值）、`stroke-width`、`fill/stroke`。
- **几何不动**：改写前后各算一次坐标/文本指纹，两张指纹必须一致，作为"没有篡改科学内容"的证据。
- **中性色不迁移**：饱和度低于 0.15 的轴/边框/文字色只做深浅归一，不参与色相映射，避免把黑轴改成灰轴。
- **配色收敂到固定色板**：彩色元素映射到 8 色色盲友好色板的最近邻，色板写进 `style.json`。
- **字号层级保留**：不为了"看起来统一"而把所有字号拉平，只合并几乎相同的字号。

## 失败处置

| 情况 | 行为 |
|---|---|
| 没有 SVG | `status=no_inputs` |
| 几何指纹变化 | `status=partial`，明确提示需人工核查 |
| 渲染器缺失 | SVG 照常交付，PNG 检查项判失败 |

## 边界

- 不重画图形、不替换图标形状、不生成新的科学内容。
- 不使用生图模型重绘，保证同一图稿每次运行结果一致。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
