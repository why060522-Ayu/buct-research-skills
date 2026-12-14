# 增益证据 · fig export

这份文件回答一个问题：**加载本 Skill 与不加载，差别在哪里，评审怎么自己验。**

## 1. 对照设计（可复算，不靠自述）

固定案例由组织方给出，基础 Agent 与本 Skill 拿到同一份输入、同样的工具权限与环境。
本包不提供「裸模型得了多少分」这类无法复核的数字，只提供两样东西：

1. `scripts/run_case.py`：一条命令从输入跑到产物，产物落在输出目录；
2. `scripts/ab_audit.py`：对**任意输出目录**做逐项核查，输出 `ab_audit.json` 与 `ab_audit.md`。

评审把基础 Agent 的输出目录喂给同一个 `ab_audit.py`，得到的就是同一张表下的对照；两边的差异
是产物上的差异，不是文字上的差异。

## 2. 裸模型在本类任务上的典型做法（题面列出的失败模式）

1. 导出后不检查，尺寸、分辨率、色彩模式错了要等投稿系统退回才发现
2. 把 PNG 改名成 .tif 交付，文件头与声明格式不一致
3. 要求给了七八个参数，只落实了两三个，且没说明哪些没做

## 3. 本作品的处置与对应证据

| 检查点 | 本包的做法 | 证据字段 | 复核命令 |
|---|---|---|---|
| preflight_all_pass | 导出后回读文件，逐项 required/measured/pass | `preflight.json` | `python scripts/ab_audit.py` |
| format_magic_matches | 文件头魔数与声明格式一致（防止改后缀） | 导出文件前 8 字节 | `python scripts/ab_audit.py` |
| config_keys_covered | 导出要求里的核心参数在 preflight 中都有对应检查 | `result.json.config` | `python scripts/ab_audit.py` |
| unknown_not_claimed | 测不出的项标不可测，不写成通过 | `preflight.json` | `python scripts/ab_audit.py` |

## 4. 复跑

```bash
python scripts/run_case.py --input <案例目录> --output <输出目录>   # 产生产物
python scripts/ab_audit.py --output <输出目录> --input <案例目录>    # 逐项核查
```

## 5. 边界（避免把证据说过头）

- 本层只复核**产物本身**：能不能解析、数字是否与源一致、格式/尺寸是否达标、改动范围是否受控。
- 复核不出的项标 `pass: null` 并写明原因，不计入通过；没有实测的维度不写「已提升」。
- 覆盖面以固定案例为准，不外推到未见过的大表、非常规编码或非本族任务。
