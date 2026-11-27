# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-06",
  "output_contract": {"fields": {"notes": "array", "section_map": "array",
                                 "comparable_fields": "object", "status": "string"}},
  "paper": {"file": "paper.pdf", "pages": 9}
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-06",
  "status": "success",
  "section_map": [{"section": "3", "heading": "Results", "function": "result",
                   "para_range": "¶1-¶6", "page_range": "p.4-6"}],
  "notes": [{"field": "主要发现", "text": "胃内释放率由 41% 降至 12%",
             "locator": "§3.2 ¶2 p.5 Fig. 4a", "quantified": true, "priority": "primary"}],
  "comparable_fields": {"n": 3, "system": "whey protein emulsion", "metric": "gastric release %",
                        "effect": "decrease, 41→12", "duration": "2 h"},
  "uncertainty": []
}
```

## 说明

示意重点：定位到章节+段+页+子图；可比较字段统一量纲。
