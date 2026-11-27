# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-01",
  "output_contract": {"fields": {"translation": "object", "glossary": "array", "anchor_map": "array",
                                 "invariants": "array", "uncertainty": "array", "status": "string"}},
  "source": {"lang": "en", "target_lang": "zh", "file": "paper.pdf"},
  "text": "Solid lipid nanoparticles (SLN) were prepared ... encapsulation efficiency reached 42.3%."
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-01",
  "status": "success",
  "translation": {"target_lang": "zh", "text": "制备了固体脂质纳米粒（SLN）……包封率达到 42.3%。"},
  "glossary": [{"term_source": "solid lipid nanoparticle", "term_zh": "固体脂质纳米粒", "abbr": "SLN",
                "first_at": "¶1", "basis": "standard", "unified": true}],
  "anchor_map": [{"src_page": 1, "src_block": "¶1", "tgt_par": 1, "first_words": "Solid lipid", "spans_pages": false}],
  "invariants": [{"kind": "number", "text": "42.3%", "locator": "¶1", "note": "原样保留"}],
  "uncertainty": []
}
```

## 说明

示意重点：术语首现括注缩写、数值原样、段锚一一对应。真实案例的字段名以 `/input/case.json` 的 `output_contract` 为准。
