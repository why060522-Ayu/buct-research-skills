# 结构化笔记规则详表

## 1 骨架映射（对得上）

`section_map` 的 `function` 枚举：`background / question / method / result / discussion / limitation / conclusion`。
映射原则：按段落的**论证功能**判定，不按标题字面。例如「Materials and Methods」中的统计分析段若含纳排标准，其功能仍是 `method`，但要在 `note` 标「含纳排」。

常见错配：把 Introduction 全段标 `background`（其中含 question）；把 Discussion 的局限段标 `discussion`（应为 `limitation`）。

## 2 五要素字段（留得住）

| 要素 | 必填子字段 | 不合格写法 |
|---|---|---|
| 研究问题 | 对象、范围、待验证关系 | 「研究纳米粒」 |
| 数据与材料 | 来源、n、纳排、分组 | 「使用了样品」 |
| 方法条件 | 关键步骤 + 成立条件（温区/pH/体系/时长） | 「按标准方法」 |
| 主要发现 | 方向 + 量级 + 统计显著性 | 「效果显著」 |
| 局限与前提 | 作者自述 + 你识别的假设 | 「仍需深入研究」 |

## 3 定位体系（找得回）

优先级：`§章节 ¶段 p.页 Fig./Table 编号 子图`。PDF 必须给物理页；印刷页与 PDF 页不一致时两者都写。
表格定位到行列（`Table 2, row 4, col 3`）；图定位到子图（`Fig. 3b`）。
无法定位的三类原因：材料为扫描件无文字层、内容在补充材料、原文本身未编号——分别标 `no_text_layer / in_si / unnumbered`。

## 4 可比较字段（用得上）

固定字段集（可按题目增补）：`n`、`system`、`conditions`（pH/温度/介质）、`method`、`metric`、`effect`（方向+幅度+显著性）、`duration`。
统一规则：浓度用 mg/mL 或 %(w/v) 并注明换算；温度用 °C；时间用 h/min；效应写「increase/decrease + 倍数或百分点 + P 值」。
缺失填 `not_reported`，不填 0、不猜。

## 5 主次发现分离

主效应 = 作者在摘要与结论中重复强调的那条；次要发现 = 结果段出现但未进结论。二者在 `notes` 中用 `priority: primary / secondary` 标注，避免综述时把次要当主要。

## 6 交付纪律

`notes` 条数与 `argument_chain` 环数应大致匹配（每条主张至少一环证据）；`comparable_fields` 缺项写 `not_reported`；`uncertainty` 记录读不出、读不准、原文冲突三类。
