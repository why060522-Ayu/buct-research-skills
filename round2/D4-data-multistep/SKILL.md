---
name: research-data-multistep
description: Chain import, cleaning, statistics, figures and report into one reproducible run with a step log and per-step row/hash records. Use when a case asks for an end-to-end analysis from raw tables to a report.
---

# 科研多步骤数据分析 Skill

## 何时使用

案例要求从原始表一路推进到可交回的报告，且需要过程可复核、失败可定位。

## 一条命令跑完

```bash
python scripts/run_case.py --input /input --output /app/output --mode steps
```

脚本自己读 `/input/case.json`（含 `case_id` 与 `output_contract`）、`task.md` 和同目录下的表格文件；不需要先手工探查数据。若契约字段名与默认产物不同，脚本会把能映射的字段填进 `result.json.contract`，映射不到的置 `null` 并在 `uncertainty` 里列出。

## 产出

| 文件 | 内容 | 复核方式 |
|---|---|---|
| `steps.jsonl` | 每步 status / rows_in / rows_out / 关键参数 | 打开文件核对 |
| `mapping.csv` | 多表字段映射（文件名、行列数、字段清单） | 打开文件核对 |
| `cleaned.csv` | 清洗后主表 | 打开文件核对 |
| `report.md` | 五段式报告：导入→清洗→统计→图→结论 | 打开文件核对 |
| `figures/figure1.png|svg` | 主结果图 | 打开文件核对 |
| `result.json` | 契约字段 + 步骤状态 + 自检 | 打开文件核对 |

## 判定规则（写在代码里，不靠临场发挥）

- 用显式步骤状态机编排，每步落盘 rows_in/rows_out 与产物，任一步失败留可恢复点而不是整体崩掉
- 跨表输入先做字段映射表，再统一到标准列名与单位，映射结果可回读
- 报告正文数字从步骤产物回填，渲染后做一次正则校验，确保正文与表格同源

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
