---
name: research-data-statistics
description: Run descriptive and inferential statistics with pre-checks, effect sizes and confidence intervals, and write an interpretation a researcher can act on. Use when a case asks whether groups differ, how large the difference is, or how certain the estimate is.
---

# 统计分析与结果解读

## 何时使用

案例要求对科研数据做组间比较或给出统计结论（描述统计、检验选择、效应量、置信区间、结果解读）。

## 一条命令跑完

```bash
python scripts/run_case.py --input /input --output /app/output --mode stats
```

脚本自己读 `/input/case.json`（含 `case_id` 与 `output_contract`）、`task.md` 和同目录下的表格文件；不需要先手工探查数据。若契约字段名与默认产物不同，脚本会把能映射的字段填进 `result.json.contract`，映射不到的置 `null` 并在 `uncertainty` 里列出。

## 产出

| 文件 | 内容 | 复核方式 |
|---|---|---|
| `cleaned.csv` | 清洗后表格（缺失/重复/单位已处理） | 打开文件核对 |
| `qc_report.json` | 样本量、缺失与异常标记记录 | 打开文件核对 |
| `report.md` | 描述统计表 + 检验选择依据 + 效应量 + CI + 解读 | 打开文件核对 |
| `figures/figure1.png|svg` | 组间比较图（均值±SD，标注 n） | 打开文件核对 |
| `result.json` | 契约字段（含 p 值/效应量）+ 自检 + 哈希 | 打开文件核对 |

## 判定规则（写在代码里，不靠临场发挥）

- 先做正态性（n≤50 用 Shapiro-Wilk，否则 D'Agostino）与方差齐性（Levene）检查，再决定检验方法，判定过程写进报告
- 两组参数用 t/Welch，非参数用 Mann-Whitney；三组以上用 ANOVA 或 Kruskal-Wallis，并做 BH 校正的两两比较
- 效应量（Cohen's d / eta² / rank-biserial）与 95% 置信区间和检验同源计算，禁止只报 p 值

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
