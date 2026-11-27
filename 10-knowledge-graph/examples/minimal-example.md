# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-10",
  "output_contract": {"fields": {"nodes": "array", "edges": "array", "queries": "array",
                                 "disambiguation": "array", "export": "object", "status": "string"}},
  "queries": [{"id": "Q1", "pattern": "?m improves gastric stability"}]
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-10",
  "status": "success",
  "nodes": [{"id": "M1", "label": "enzymatic interface crosslinking", "type": "method",
             "aliases": ["EIC"], "evidence": [{"paper": "zhang2021", "locator": "§2.1 p.3", "quote": "laccase"}]}],
  "edges": [{"id": "E1", "source": "M1", "predicate": "improves", "target": "gastric stability",
             "direction": "increase", "qualifiers": {"pH": "3.0"}, "certainty": "high",
             "evidence": [{"paper": "zhang2021", "locator": "Fig. 4a", "quote": "release 12%"}]}],
  "queries": [{"id": "Q1", "result": [{"path": ["M1", "E1", "gastric stability"], "evidence": ["Fig. 4a"]}]}],
  "disambiguation": [],
  "export": {"format": "json", "file": "output/graph.json", "n_nodes": 1, "n_edges": 1}
}
```

## 说明

示意重点：边带证据与限定、查询给逐跳回溯、计数与实际一致。
