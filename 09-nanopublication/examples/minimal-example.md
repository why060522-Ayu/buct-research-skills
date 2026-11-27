# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-09",
  "output_contract": {"fields": {"assertions": "array", "evidence": "array",
                                 "provenance": "object", "export": "object", "status": "string"}},
  "format": "json-ld"
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-09",
  "status": "success",
  "assertions": [{"id": "A1", "subject": "crosslinked emulsion", "predicate": "reduces",
                  "object": "gastric release", "direction": "decrease", "magnitude": "41%→12%",
                  "unit": "%", "qualifiers": {"pH": "3.0"}, "assertion_type": "finding"}],
  "evidence": [{"id": "E1", "assertion_id": "A1", "quote": "decreased from 41% to 12%",
                "page": 5, "paragraph_id": "§3.2 ¶2", "figure_id": "Fig. 4a"}],
  "provenance": {"paper_doi": "10.1016/j.foodhyd.2021.106xxx", "first_author": "Zhang",
                 "year": 2021, "version": "published"},
  "export": {"format": "json-ld", "file": "output/nanopubs.jsonld", "n_assertions": 1, "n_evidence": 1}
}
```

## 说明

示意重点：一句一断言、证据指向原文、链路字段齐全。
