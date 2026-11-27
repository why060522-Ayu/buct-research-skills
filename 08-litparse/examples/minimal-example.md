# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-08",
  "output_contract": {"fields": {"blocks": "array", "structure": "object",
                                 "furniture": "array", "quality": "object", "status": "string"}},
  "pdf": {"file": "paper.pdf", "pages": 8, "two_column": true}
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-08",
  "status": "success",
  "blocks": [{"block_id": "B0012", "type": "body", "page": 3, "bbox": [72, 480, 300, 640],
              "text": "The emulsion was homogenized at 12000 rpm for 2 min."}],
  "structure": {"headings": [{"level": 2, "heading": "3.2 Emulsion preparation", "page": 3}],
                "tables": [{"id": "T2", "page": 5, "rows": 6, "cols": 4}]},
  "furniture": [{"page": 3, "type": "header", "text": "Food Hydrocolloids 120 (2021) 106"}],
  "quality": {"char_ratio": 0.98, "captions_found": 5, "spot_check": "p.3 逐行比对一致"},
  "uncertainty": []
}
```

## 说明

示意重点：块级定位、栏页标记、质量指标可核。
