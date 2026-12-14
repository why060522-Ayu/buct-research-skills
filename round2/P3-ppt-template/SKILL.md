---
name: deck-template-fit
description: Fit paper content into a supplied pptx template, inheriting its masters, layouts and theme fonts, and audit layout usage plus a single typography ladder. Use when a case requires a deck that truly follows a given template rather than a default theme.
---

# 学术 PPT 模板与格式适配

## 何时使用

案例给出一份指定模板（`.pptx/.potx`）与论文材料，要求整册在模板的母版、版式、占位符与字号规范内成稿，并说明每页用了哪个版式。

## 一条命令

```bash
python scripts/run_case.py --input /input --output /app/output
```

## 产出

| 文件 | 内容 |
|---|---|
| `deck.pptx` | 套用模板的整册成稿 |
| `layout_usage.csv` | 每页所用版式、该版式是否来自模板、占位符与形状数量 |
| `template_layouts.csv` | 模板全部版式与占位符清单（套用依据） |
| `result.json` | 继承率、字号阶梯、越界审计 |

## 处理规则

- **先枚举再套用**：解析模板全部 `slide_layouts` 与占位符类型，按"有标题 + 有正文（+ 有图片位）"打分选版式，记录每页选择。
- **真继承**：不显式设置字体名，让主题字体生效；只设置字号与必要的位置。
- **单一阶梯**：标题只用 24/28，正文只用 11/14/16/18，图注固定 11；越出这个集合即判检查失败。
- **模板优先**：找不到合适版式时用最接近的，不新建母版、不改主题色。

## 自检

保存后重新打开：统计每页 `slide_layout.name` 是否属于模板版式集合（继承率须 100%）、正文与标题字号是否落在阶梯内、是否有元素越界。

## 失败处置

| 情况 | 行为 |
|---|---|
| 无模板 | `status=no_inputs`，不谎称已套用 |
| 模板无正文占位符 | 用文本框兜底并在 `layout_usage.csv` 标注 |
| 无 soffice | 不声称已做 PDF 渲染验证 |

## 边界

- 不修改模板母版、不替换主题配色与字体方案。
- 不为"好看"擅自加页或改版式结构。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
