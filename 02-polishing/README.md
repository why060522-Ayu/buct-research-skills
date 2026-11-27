# minimal-edit-polisher · 学术语言润色｜最小编辑、强度守恒、逐句留痕

在不动作者主张的前提下把学术文本改对、改像：**只改错处、每处改动留原文/改文/类型/理由、限定强度只降不升、术语全篇一元**。产物是「润色后全文 + 逐句修改清单 + 术语表 + 强度变化记录」，不是整段重写。

## 文件结构

```
SKILL.md                    # 入口：运行时纪律、四问判据、任务流程、硬性要求、异常降级
references/rules.md         # 领域规则详表（判据的判定依据，改动即全局生效）
references/checklist.md     # 逐项验收清单（对齐四问，交付前勾）
examples/minimal-example.md # 最小调用示例（输入片段 → 结果片段，标注为示意）
scripts/verify.py           # 交付前自检：契约字段、产物存在性、可疑空值
GITHUB_URL.txt              # 本包在公开仓库中的位置
```

## 调用方式

把本目录整体挂到 `/skills/weekly-skill`（或 `--skill` 指向本目录），Agent 按 `SKILL.md` 的「运行时纪律 → 四问 → 任务流程」执行，终稿写 `/app/output/result.json`。

## 输入 / 输出

- 输入：`/input/case.json`（含 `output_contract`）、`/input/task.md`、材料原件。
- 输出：`/app/output/result.json`，顶层为契约全部字段 + 原样 `case_id` + `status` + 证据定位 + `uncertainty`。

## 依赖与限制

- 仅用 Python 3.10+ 标准库；`scripts/verify.py` 不联网、不写 `/input`。
- 规则覆盖常见情况，不替代领域专家判断；判据冲突时按 `SKILL.md`「维护」节的优先级取舍。
- 材料缺失、读不出、工具失败一律显式标注，不猜测补齐。

## 自检

```bash
python scripts/verify.py --case /input/case.json --result /app/output/result.json
```
