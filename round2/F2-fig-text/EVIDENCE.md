# 增益证据 · fig text

这份文件回答一个问题：**加载本 Skill 与不加载，差别在哪里，评审怎么自己验。**

## 1. 对照设计（可复算，不靠自述）

固定案例由组织方给出，基础 Agent 与本 Skill 拿到同一份输入、同样的工具权限与环境。
本包不提供「裸模型得了多少分」这类无法复核的数字，只提供两样东西：

1. `scripts/run_case.py`：一条命令从输入跑到产物，产物落在输出目录；
2. `scripts/ab_audit.py`：对**任意输出目录**做逐项核查，输出 `ab_audit.json` 与 `ab_audit.md`。

评审把基础 Agent 的输出目录喂给同一个 `ab_audit.py`，得到的就是同一张表下的对照；两边的差异
是产物上的差异，不是文字上的差异。

## 2. 裸模型在本类任务上的典型做法（题面列出的失败模式）

1. 只改截图里的像素，矢量文本还是错的，返修时又要重画一遍
2. 改了 A 处漏了 B 处，同一术语在图里出现两种写法
3. 为塞下译文把字号压到不可读，或破坏原有字号阶梯

## 3. 本作品的处置与对应证据

| 检查点 | 本包的做法 | 证据字段 | 复核命令 |
|---|---|---|---|
| labels_applied | 只改图稿里真实存在的文本节点，配置里对不上的条目不乱改 | `label_check.csv` | `python scripts/ab_audit.py` |
| no_residual_wrong_text | 输出 SVG 中不再存在原错字（精确比对，不用子串） | `figure_fixed.svg` 文本节点 | `python scripts/ab_audit.py` |
| bilingual_stacked | 双语按 `<tspan>` 堆叠在同一标签内，不另存一份文件 | `figure_fixed.svg` | `python scripts/ab_audit.py` |
| font_floor_respected | 改写后字号不低于原字号 85% | `label_check.csv` | `python scripts/ab_audit.py` |

## 4. 复跑

```bash
python scripts/run_case.py --input <案例目录> --output <输出目录>   # 产生产物
python scripts/ab_audit.py --output <输出目录> --input <案例目录>    # 逐项核查
```

## 5. 边界（避免把证据说过头）

- 本层只复核**产物本身**：能不能解析、数字是否与源一致、格式/尺寸是否达标、改动范围是否受控。
- 复核不出的项标 `pass: null` 并写明原因，不计入通过；没有实测的维度不写「已提升」。
- 覆盖面以固定案例为准，不外推到未见过的大表、非常规编码或非本族任务。
