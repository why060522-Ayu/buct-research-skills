# 增益证据 · data multistep

这份文件回答一个问题：**加载本 Skill 与不加载，差别在哪里，评审怎么自己验。**

## 1. 对照设计（可复算，不靠自述）

固定案例由组织方给出，基础 Agent 与本 Skill 拿到同一份输入、同样的工具权限与环境。
本包不提供「裸模型得了多少分」这类无法复核的数字，只提供两样东西：

1. `scripts/run_case.py`：一条命令从输入跑到产物，产物落在输出目录；
2. `scripts/ab_audit.py`：对**任意输出目录**做逐项核查，输出 `ab_audit.json` 与 `ab_audit.md`。

评审把基础 Agent 的输出目录喂给同一个 `ab_audit.py`，得到的就是同一张表下的对照；两边的差异
是产物上的差异，不是文字上的差异。

## 2. 裸模型在本类任务上的典型做法（题面列出的失败模式）

1. 缺失值按列均值一填了事，「未检测」「低于检出限」「真值 0」混同
2. 去重只删整行完全相同的记录，近似重复（大小写/空格/单位写法）留在表里
3. 单位换算丢精度，或列名与目标单位不同步，事后无法反算回原表
4. 质量报告用自然语言描述，数字与清洗后的表对不上
5. 失败时直接覆盖原文件，没有回退点，也说不清每步改了多少行

## 3. 本作品的处置与对应证据

| 检查点 | 本包的做法 | 证据字段 | 复核命令 |
|---|---|---|---|
| sentinel_semantics | 哨兵值先分类（missing / missing_code / not_detected / below_lod）再置空，并留 `__missing_reason` 溯源 | `qc_report.json.field_issues`、`cleaned.csv` | `python scripts/ab_audit.py` |
| dedupe_key_real | 按数据字典推断的真实主键去重，保留最完整一条并记录删除行数 | `rules.json.dedupe_key`、`qc_report.json.duplicates_removed` | `python scripts/ab_audit.py` |
| unit_roundtrip | 换算走显式映射表，用系数可反算回原列（factor=1 表示仅统一列名） | `rules.json.unit_conversions` | `python scripts/ab_audit.py` |
| no_silent_zero_fill | 缺失不填 0；确有 0 值时能与缺失区分 | `cleaned.csv.__missing_reason` | `python scripts/ab_audit.py` |
| report_matches_table | 报告描述统计表逐格由清洗表复算 | `report.md` × `cleaned.csv` | `python scripts/ab_audit.py` |
| provenance_columns | 每个空值都带原因列 | `cleaned.csv` 列名 | `python scripts/ab_audit.py` |
| inputs_untouched | 原文件不被覆盖，运行可回退 | 输入目录 mtime vs `result.json` | `python scripts/ab_audit.py` |

## 4. 复跑

```bash
python scripts/run_case.py --input <案例目录> --output <输出目录>   # 产生产物
python scripts/ab_audit.py --output <输出目录> --input <案例目录>    # 逐项核查
```

## 5. 边界（避免把证据说过头）

- 本层只复核**产物本身**：能不能解析、数字是否与源一致、格式/尺寸是否达标、改动范围是否受控。
- 复核不出的项标 `pass: null` 并写明原因，不计入通过；没有实测的维度不写「已提升」。
- 覆盖面以固定案例为准，不外推到未见过的大表、非常规编码或非本族任务。
