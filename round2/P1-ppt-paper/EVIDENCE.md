# 增益证据 · ppt paper

这份文件回答一个问题：**加载本 Skill 与不加载，差别在哪里，评审怎么自己验。**

## 1. 对照设计（可复算，不靠自述）

固定案例由组织方给出，基础 Agent 与本 Skill 拿到同一份输入、同样的工具权限与环境。
本包不提供「裸模型得了多少分」这类无法复核的数字，只提供两样东西：

1. `scripts/run_case.py`：一条命令从输入跑到产物，产物落在输出目录；
2. `scripts/ab_audit.py`：对**任意输出目录**做逐项核查，输出 `ab_audit.json` 与 `ab_audit.md`。

评审把基础 Agent 的输出目录喂给同一个 `ab_audit.py`，得到的就是同一张表下的对照；两边的差异
是产物上的差异，不是文字上的差异。

## 2. 裸模型在本类任务上的典型做法（题面列出的失败模式）

1. 把论文段落整段搬进文本框，放映时溢出版面
2. 生成只有标题的空壳页，讲稿还得重写一遍
3. PPT 里的数字说不出来自论文哪一段，答辩被追问就断链

## 3. 本作品的处置与对应证据

| 检查点 | 本包的做法 | 证据字段 | 复核命令 |
|---|---|---|---|
| evidence_map_complete | 每页对应论文中的证据位置 | `evidence_map.csv` | `python scripts/ab_audit.py` |
| speaker_notes | 每页带讲稿备注 | `result.json.slides[].has_notes` | `python scripts/ab_audit.py` |
| figure_embedded | 论文插图嵌入版面而不是只写文字 | `deck.pptx` 的 `ppt/media/` | `python scripts/ab_audit.py` |
| no_text_overflow | 版面审计拦截溢出与越界 | `result.json.issues` | `python scripts/ab_audit.py` |

## 4. 复跑

```bash
python scripts/run_case.py --input <案例目录> --output <输出目录>   # 产生产物
python scripts/ab_audit.py --output <输出目录> --input <案例目录>    # 逐项核查
```

## 5. 边界（避免把证据说过头）

- 本层只复核**产物本身**：能不能解析、数字是否与源一致、格式/尺寸是否达标、改动范围是否受控。
- 复核不出的项标 `pass: null` 并写明原因，不计入通过；没有实测的维度不写「已提升」。
- 覆盖面以固定案例为准，不外推到未见过的大表、非常规编码或非本族任务。
