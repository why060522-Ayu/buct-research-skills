# Nanopublication 规则详表

## 1 断言拆分（拆得细）

可判定性检验：把断言写成 `主体—谓词—客体` 后，问「这条能被一次实验否证吗」。不能 → 还需拆或降级为 `qualifier`。

拆分示例：
- 原句「交联显著降低胃内释放并提高肠道吸收」→ A1「交联降低胃内释放」（finding）、A2「交联提高肠道吸收」（finding）。
- 原句「在 pH 3 条件下，交联样品 2 h 释放 12%」→ 一条 finding + qualifiers{pH:3, time:2h}。

禁止：把「本研究首次提出……」写成断言（属主张而非发现）；把「可能通过……机制」写成 `mechanism` 之外的强断言。

## 2 断言语义字段

| 字段 | 取值 | 说明 |
|---|---|---|
| assertion_type | finding / method / association / mechanism / limitation | 决定强度与证据要求 |
| direction | increase / decrease / no_change / mixed | 无量化的定性结论也必须有方向 |
| magnitude | 数值或 `qualitative` | 与 unit 配对 |
| qualifiers | 条件键值 | 体系、温区、pH、时长、n、体外/体内 |

强度纪律：`association` 不得写成 `causes`；`mechanism` 需原文明确机制表述；`limitation` 只能来自作者自述或数据边界。

## 3 证据最小化（对得上）

最短可支撑片段判定：删去该片段中任一从句后断言不再成立 → 已是最小；仍成立 → 可继续删。
证据类型四种：`text_span`（正文句）、`figure`（子图 + 读数）、`table`（表+行列）、`caption`（题注）。
禁止：用 Introduction 的领域背景当结果断言证据；用综述段落当原始证据。

## 4 出处链（追得回）

必填：DOI 或 PMID（二者至少一）、题名、第一作者姓、年份、版本（`preprint / published / revised`）。
可选：期刊、卷期页、retrieved_at、license。
版本纪律：预印本与正式版结论不同则分别建断言，`version` 区分；不得用正式版信息覆盖预印本证据。

## 5 序列化（读得懂）

JSON-LD 最小结构：`@context`（含 np/assertion/evidence 词表）、`@id`（稳定 URI 或 `np:<sha1>`）、`assertion`、`evidence[]`、`provenance`。
校验四项：JSON 可解析；必填字段非空；`evidence.assertion_id` 全部命中；无未被引用的证据（孤儿）。
TRiG 导出时保留相同三元组语义，命名空间前缀固定。

## 6 交付纪律

`assertions` 与 `evidence` 一一可追；`export.n_assertions` 与实际条数一致；`uncertainty` 记录原文无法判定类型、单位缺失、版本冲突三类。
