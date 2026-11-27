# 科研 Agent Skill 作品集（10 个赛道）

面向科研阅读与学术写作的 10 个 Agent Skill，每个目录是一个可独立加载的最小成果包：
`SKILL.md`（运行时纪律 + 四问判据 + 任务流程 + 硬性要求）+ `references/`（判据依据与验收清单）+ `examples/`（接口形状示意）+ `scripts/verify.py`（交付前自检）。

## 目录

| 目录 | 对应赛题 | 核心能力 | 四问判据 |
|---|---|---|---|
| [01-translation](./01-translation) | 阅读03 文献翻译 | 术语先冻结 + 段锚对齐 + 回译抽查 | 术语稳·段落全·关系准·可核验 |
| [02-polishing](./02-polishing) | 写作02 学术语言润色 | 最小编辑 + 强度五级守恒 + 逐句留痕 | 改得对·说得像·没改坏·讲得清 |
| [03-citations](./03-citations) | 写作04 参考文献与引用管理 | 断言挂靠 + 编号同步 + 重复合并 + 存在性核验 | 挂得对·编得顺·收得净·对得上 |
| [04-intro-related](./04-intro-related) | 写作08 引言与相关工作 | 四层脉络 + 分组比较表 + 缺口→贡献映射 | 立得住·分得清·说得实·对得上 |
| [05-methods-experiments](./05-methods-experiments) | 写作09 方法与实验章节 | 12 项必备 + 参数溯源 + 复现六项 | 写得全·写得准·做得着·说得住 |
| [06-structured-notes](./06-structured-notes) | 阅读10 文献总结与结构化笔记 | 骨架映射 + 五要素 + 定位回链 | 对得上·留得住·找得回·用得上 |
| [07-latex](./07-latex) | 写作13 LaTeX 写作与编译 | 编译闭环 + 模板必填项 + 复现要素 | 编译得通·改得对·交得可用·复现得了 |
| [08-litparse](./08-litparse) | 阅读01 文献文档解析 | 区块分类 + 阅读序重建 + 结构还原 | 提得全·排得对·拆得清·核得回 |
| [09-nanopublication](./09-nanopublication) | 阅读14 Nanopublication | 断言原子化 + 最小证据 + 出处链 | 拆得细·对得上·追得回·读得懂 |
| [10-knowledge-graph](./10-knowledge-graph) | 阅读15 文献知识图谱构建 | 两轮构建 + 证据边 + 别名消歧 | 抽得准·连得对·对得齐·查得到回得去 |

## 共同设计

1. **运行时契约优先**：每个 `SKILL.md` 开头即要求读 `/input/case.json` 的 `output_contract`，`result.json` 顶层原样带契约全部字段与 `case_id`；先把有证据的部分与真实状态（`partial`）写盘，再逐轮补全，避免用空壳冒充完成。
2. **判据可核**：题面「四个问题」原词进 `SKILL.md` 的四问表，每条给出落到具体步骤与字段的落点；`references/checklist.md` 是交付前的勾选清单，不是宣言。
3. **缺口显式**：材料缺失、读不出、源内冲突、工具失败分别可辨（`not_reported / conflicting / missing / unreadable / tool_failed`），一律给定位与建议动作；不据标签补造数据。
4. **预算自觉**：按 64 次模型请求 / 900 秒的运行时预算安排批处理与保存节奏，临交付跑 `scripts/verify.py` 核契约字段与产物存在性。

## 快速试用

```bash
python 02-polishing/scripts/verify.py --case /input/case.json --result /app/output/result.json
```

## 许可

MIT
