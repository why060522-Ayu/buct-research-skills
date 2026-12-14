---
name: paper-to-deck
description: Turn a paper into an academic deck with one claim per slide, figure captions kept with their source, speaker notes on every page and a page-to-source evidence map. Use when a case asks to convert a paper or research material into a presentation.
---

# 论文转学术 PPT

## 何时使用

案例给出一篇论文（PDF/文本）与可选模板，要求做成结构清楚、证据可追溯、可编辑的学术汇报稿。

## 一条命令

```bash
python scripts/run_case.py --input /input --output /app/output --max-slides 10
```

## 产出

| 文件 | 内容 |
|---|---|
| `deck.pptx` | 可编辑演示稿，套用给定模板的版式（没有模板时用默认版式） |
| `evidence_map.csv` | 页 ↔ 论文来源 ↔ 页面主张 ↔ 所用版式 ↔ 正文字号 |
| `result.json` | 页数、备注覆盖、越界与溢出审计、来源哈希 |
| `figures/paper_fig*.png` | 从论文中抽取的原图（运行期产物，包内不放） |

## 处理规则

- **先抽主线再分页**：引言→方法→结果→讨论→结论五段，每段一页；每页最多 4 条主张。
- **一条主张一个出处**：每条要点保留原句（过长按逗号切分，不改变语义），`evidence_map.csv` 记录来源段落。
- **图不重画**：从论文抽原图嵌入，图注随页保留编号；不生成占位曲线。
- **数字不取整**：关键数字按句边界提取整句上下文，连单位与 p 值一起搬。
- **每页有备注**：备注写"这页要讲什么"，不重复页面文字。

## 自检

保存后重新打开文件审计：页数上限、每页是否有备注、是否有元素越出页面、文本量是否超出文本框容量、字号是否低于 10pt。任一不过则 `status=partial` 并列出问题。

## 失败处置

| 情况 | 行为 |
|---|---|
| 没有可读论文 | `status=no_inputs`，不出空稿 |
| 模板缺失 | 用默认版式并在结果里注明 |
| 无 soffice | 不声称已导出 PDF，`uncertainty` 写明未做渲染验证 |

## 边界

- 不做论文精读结论、不做数据再分析、不重绘图表。
- 不把摘要整段搬进页面；不虚构图表编号。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
