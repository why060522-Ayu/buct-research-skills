# 增益证据 · fig series

这份文件回答一个问题：**加载本 Skill 与不加载，差别在哪里，评审怎么自己验。**

## 1. 对照设计（可复算，不靠自述）

固定案例由组织方给出，基础 Agent 与本 Skill 拿到同一份输入、同样的工具权限与环境。
本包不提供「裸模型得了多少分」这类无法复核的数字，只提供两样东西：

1. `scripts/run_case.py`：一条命令从输入跑到产物，产物落在输出目录；
2. `scripts/ab_audit.py`：对**任意输出目录**做逐项核查，输出 `ab_audit.json` 与 `ab_audit.md`。

评审把基础 Agent 的输出目录喂给同一个 `ab_audit.py`，得到的就是同一张表下的对照；两边的差异
是产物上的差异，不是文字上的差异。

## 2. 裸模型在本类任务上的典型做法（题面列出的失败模式）

1. 为了统一风格顺手改了数据点、轴范围或文本，图与结论不再对应
2. 每张图各写各的字体与色值，并排放在一起看不出是同一组图
3. 只交图，不交素材映射，说不清每张图的源文件与改动

## 3. 本作品的处置与对应证据

| 检查点 | 本包的做法 | 证据字段 | 复核命令 |
|---|---|---|---|
| geometry_unchanged | 只改表现属性，坐标与文本指纹前后一致 | `*_unified.svg` 指纹 | `python scripts/ab_audit.py` |
| style_single_token | 字体梯与配色成表下发，系列图共用一个风格源 | `style.json` | `python scripts/ab_audit.py` |
| assets_traceable | 每张图的源文件与改动逐条登记 | `assets.csv` | `python scripts/ab_audit.py` |

## 4. 复跑

```bash
python scripts/run_case.py --input <案例目录> --output <输出目录>   # 产生产物
python scripts/ab_audit.py --output <输出目录> --input <案例目录>    # 逐项核查
```

## 5. 边界（避免把证据说过头）

- 本层只复核**产物本身**：能不能解析、数字是否与源一致、格式/尺寸是否达标、改动范围是否受控。
- 复核不出的项标 `pass: null` 并写明原因，不计入通过；没有实测的维度不写「已提升」。
- 覆盖面以固定案例为准，不外推到未见过的大表、非常规编码或非本族任务。
