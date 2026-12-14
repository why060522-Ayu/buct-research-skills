---
name: research-data-cleaning
description: Clean a research data table with explicit field-level rules and deliver a QC report, a rules file and a reproducible log. Use for missing values, sentinel codes, duplicate records, unit or format conversion and data-quality reporting.
---

# 科研数据清洗与处理

## 何时使用

案例要求对原始科研表格做清洗（缺失值/哨兵码/重复记录/异常值/单位与格式转换），并交付可复核的清洗表与质量报告。

## 一条命令跑完

```bash
python scripts/run_case.py --input /input --output /app/output --mode clean
```

脚本自己读 `/input/case.json`（含 `case_id` 与 `output_contract`）、`task.md` 和同目录下的表格文件；不需要先手工探查数据。若契约字段名与默认产物不同，脚本会把能映射的字段填进 `result.json.contract`，映射不到的置 `null` 并在 `uncertainty` 里列出。

## 产出

| 文件 | 内容 | 复核方式 |
|---|---|---|
| `cleaned.csv` | 清洗后表格，保留 __missing_reason 与 *__outlier 列作为溯源 | 打开文件核对 |
| `qc_report.json` | 字段级问题清单：哨兵计数、去重键与条数、类型转换、异常值 | 打开文件核对 |
| `rules.json` | 外置清洗规则：哨兵映射、去重规则、单位换算路径 | 打开文件核对 |
| `report.md` | 人读报告，数字与上述文件同源 | 打开文件核对 |
| `figures/figure1.png|svg` | 清洗后主要变量的分布/分组图 | 打开文件核对 |
| `result.json` | 契约字段 + 自检结果 + 产物哈希 + 运行信息 | 打开文件核对 |

## 判定规则（写在代码里，不靠临场发挥）

- 哨兵值先分类再处理：`-999` 记 missing_code、`未检测/ND` 记 not_detected、`<LOD` 记 below_lod，不与真值 0 混同
- 去重按数据字典推断的真实主键（样品号/受试者号/时间戳），保留最完整一条，并记录删了多少行
- 单位换算走显式映射表，换算后列名同步改为目标单位，原列名与系数留在 rules.json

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
