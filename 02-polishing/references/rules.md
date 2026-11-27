# 润色规则详表

## 1 强度五级表（没改坏的唯一判定依据）

| 级 | 强度 | 中文典型词 | English markers |
|---|---|---|---|
| 5 | 强断言 | 证明、证实、必然、总是 | prove, demonstrate, establish, always, is (unqualified) |
| 4 | 较强 | 表明、显示、显著、强烈支持 | show, indicate, reveal, significantly, strongly support |
| 3 | 中等 | 提示、支持、与……相关、倾向于 | suggest, support, is associated/correlated with, tend to |
| 2 | 较弱 | 可能、似乎、或许 | may, might, could, appear, seem |
| 1 | 最弱 | 尚不清楚、有待研究、初步 | remains unclear, warrants further study, preliminary |

判定顺序：先看主句谓词的断言动词，再看情态词，最后看副词修饰（significantly / strongly）。三者不一致时取最低级。

## 2 守恒八条

1. 相关 ≠ 因果：`associated with / correlated with` 不得改 `causes / leads to / drives`；反向也需记录。
2. 升级禁止：`suggest→demonstrate`、`may→will`、`possible→confirmed` 一律禁止。
3. 降级需记录：`demonstrate→suggest` 必须进 `hedge_changes` 并说明（如数据只支持相关）。
4. 否定范围：`not all / few / rarely / only if / unless / except` 等价保留。
5. 量词：`some / most / all / at least / up to` 量级不变。
6. 条件限定：`in vitro / at 25 °C / for n = 3 / assuming Y` 随句保留。
7. 数值单位：数字、单位、有效数字、`P < 0.05`、置信区间一字不改。
8. 引用图表：`[12]`、`(Smith, 2020)`、`Fig. 2`、`表 1` 指向不变。

冲突优先级：数值/引用/图表 > 否定与量词 > 因果方向 > 强度等级 > 措辞风格。

## 3 六类改动的判据（改得对）

| type | 触发条件（必须可指出） | 不触发 |
|---|---|---|
| grammar | 主谓不一致、时态错、冠词缺失、悬垂修饰、标点误用 | 句子能读但「不够地道」 |
| usage | 搭配错误（`perform an experiment` 而非 `do`）、介词误用、词性误用 | 同义替换 |
| register | 口语词、宣传语（`remarkably`、`novel` 滥用）、人称误用、缩略口语 | 学科惯例的强势表达 |
| terminology | 同一概念两种写法、缩写未统一、大小写/连字符不一致 | 作者刻意的近义区分 |
| clarity | 一句超 45 词且含三个以上从句、指代不明、冗余堆叠 | 长但结构清楚的句子 |
| format | 标点全半角、空格、连字符、上下标格式 | 任何改动数值的「格式」 |

## 4 五类文体的语域要点（说得像）

- 期刊论文：第三人称、过去时叙述实验、现在时陈述结论；避免 `we can see`、`very`、`a lot of`。
- 学位论文：允许第一人称单数（视院校规定）、章节自指（本章/本节）、更完整的过渡句。
- 基金申请书：主张可强但不能空（每句强断言要有前期数据支撑），突出可行性与创新点。
- 审稿回复：先致谢再答，逐条对应 comment 编号；不同意时给证据，不用 `we disagree`。
- 英文摘要：一句一信息，不用缩写首现未展开、不用引用编号、不用图表指向。

## 5 中式英语高频清单（中译英场景）

`according to the experiment` → `in our experiment`；`the reason is because` → `because`；`more and more` → `increasingly`；`pay attention to` → `note that`；`it is obviously that` → `it is clear that`；`research the effect` → `investigate the effect`。改这类只改搭配，不动信息。

## 6 输出纪律

- `edits` 的 `location` 统一用 `§章节 ¶段 sent.句`，与原文编号一致。
- 每条 `reason` 一句话，写「改了什么 + 为什么」，不写「使表达更自然」这类空话。
- 未改的句子也要有条目：`type: no-change`，`revised` 与 `original` 相同。
- 交付前统计：原文句数 = 改动句数 + no-change 句数；不等则清单有漏。
