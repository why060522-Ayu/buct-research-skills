# reproducible-methods-writer · 方法与实验章节｜参数溯源、复做可行、缺口显式

把方法写到别人能复做：**每个参数都能追到配置/日志/代码、复现要素（版本/环境/种子/命令）给全、写不出的地方标 `not_reported` 而不是补一个顺眼的数**。产物是「方法章节 + 参数溯源表 + 复现清单 + 缺口清单」。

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
