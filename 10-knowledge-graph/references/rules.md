# 知识图谱规则详表

## 1 实体类型与抽取（抽得准）

| 类型 | 判据 | 反例 |
|---|---|---|
| researcher | 作者、课题组 | 「研究者们」 |
| material | 具体物质/材料/配方 | 「材料」泛指 |
| method | 有名称的方法/工艺/模型 | 「方法」泛指 |
| task | 任务/应用场景 | 「应用」泛指 |
| metric | 指标名（含单位） | 「性能」 |
| finding | 有方向的结论 | 「结果较好」 |
| condition | 温区/pH/剂量/时长 | — |
| dataset | 具名数据集/样本集 | 「数据」 |

只抽原文 surface form；泛指不建节点；作者自造缩写保留并标 `abbr_unresolved`（若未展开）。

## 2 关系词表（连得对）

`uses`（用某方法/材料）、`improves / reduces`（方向性效果）、`compares_with`（须带基线）、`measured_by`（指标测量方式）、`applied_to`（应用对象）、`composed_of`（组成）、`reports`（论文报告某结论）。

方向纪律：`improves` 必须给 `direction` 与基线；`compares_with` 必须给 `qualifiers.vs`；`reports` 只用于「论文→结论」，不用于实体之间。

## 3 证据与限定（连得对）

每条边至少一条 evidence，`locator` 到页/段/图表。`certainty` 三档：`high`（原文明确陈述 + 数据）、`medium`（原文明确但无数据）、`low`（原文暗示，需人工确认；默认不建边）。

限定词必填项（有则填）：`pH / temperature / dose / duration / n / in_vitro|in_vivo / vs（基线）/ version`。
同向不同条件 → 独立边；极性相反 → 分别建边并记 `polarity`。

## 4 消歧（对得齐）

强依据：DOI、化学登记号、UniProt/基因 ID、论文内 `（ABBR）` 展开、同一作者同一命名。
弱依据：字面相同、缩写相同、译名相同 → 只做候选，不自动合并。
输出 `disambiguation[]`：候选列表、决定（`merge / keep_separate`）、依据、残余风险。
合并后 `aliases` 保留全部写法，便于后续检索。

## 5 查询与回溯（查得到、回得去）

单边查询：按 `source/target/predicate/qualifiers` 至少给一项匹配。
路径查询：2–4 跳，返回逐跳节点与边及每条边的证据；路径只表示「这些边能连起来」，不推出新事实或因果。
结果三态：`matched / ambiguous（多候选）/ no_match`；超搜索上限标 `truncated` 并给上限值。

## 6 导出与校验

JSON 顶层 `{nodes, edges, queries}`；GraphML 把 evidence 写为边属性；CSV 分 `nodes.csv` 与 `edges.csv`。
校验：端点在 nodes 中存在、ID 唯一、无自环（除非原文明确）、`n_nodes/n_edges` 与实际一致。
