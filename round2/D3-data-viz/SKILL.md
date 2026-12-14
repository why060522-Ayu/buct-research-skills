---
name: research-data-visualization
description: Choose a chart type from the data shape, encode it readably, write a self-contained caption and export publication-ready PNG plus editable SVG. Use when a case asks for figures from a data table.
---

# 科研数据可视化

## 何时使用

案例要求把科研数据画成可投稿/可进报告的图件，并给出图注与导出规格。

## 一条命令跑完

```bash
python scripts/run_case.py --input /input --output /app/output --mode viz
```

脚本自己读 `/input/case.json`（含 `case_id` 与 `output_contract`）、`task.md` 和同目录下的表格文件；不需要先手工探查数据。若契约字段名与默认产物不同，脚本会把能映射的字段填进 `result.json.contract`，映射不到的置 `null` 并在 `uncertainty` 里列出。

## 产出

| 文件 | 内容 | 复核方式 |
|---|---|---|
| `figures/figure1.png` | 300 dpi 位图 | 打开文件核对 |
| `figures/figure1.svg` | 矢量图，文本可编辑 | 打开文件核对 |
| `figure_caption.md` | 图注：单位、误差线定义、n、统计方法、选型理由与否决项 | 打开文件核对 |
| `report.md` | 完整分析报告（含图表章节） | 打开文件核对 |
| `result.json` | 契约字段 + 图件元数据 + 自检 | 打开文件核对 |

## 判定规则（写在代码里，不靠临场发挥）

- 按“数据类型 × 分析目的”选图：分组比较用均值柱+SD，双连续用散点+趋势，单变量用直方图；报告里写明否决了哪些图型及理由
- 配色固定为色盲友好色板，字号下限与线宽写进样式，负号与中文标签单独校验
- 图注必须能脱离正文读懂：单位、误差线含义、样本量、统计方法一次写全

## 自检

脚本落盘后回读产物：清洗表能否解析、行数是否与报告一致、每个数值列的均值能否由成品表复算、图件宽度是否达到 300 dpi 要求。任一检查失败时 `result.json.status` 记为 `partial`，`checks` 里写明 required/measured/pass，不掩盖失败。

## 失败处置

| 情况 | 行为 |
|---|---|
| 输入目录没有表格 | `status=no_inputs`，写明缺什么，不产出伪造结果 |
| 编码/分隔符异常 | 依次尝试 utf-8-sig / utf-8 / gb18030 / gbk / latin-1，并自动嗅探分隔符 |
| 空表或全列缺失 | 保留表结构与问题清单，统计与图件跳过并在报告中说明 |
| 主键冲突 | 按完整度保留一条，删除条数写进 `qc_report.json` |
| 样本量过小 | 检验降级或跳过，报告标注不稳定，不给结论性措辞 |

## 边界

- 只做题目要求的清洗/统计/图件/报告，不扩展到实验设计、文献综述或论文写作。
- 异常值默认只标记不删除，删除必须由案例明确要求。
- 不联网、不安装依赖、不读取 `/input` 之外的路径。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
