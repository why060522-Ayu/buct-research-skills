# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-02",
  "output_contract": {"fields": {"polished_text": "string", "edits": "array", "terminology": "array",
                                 "hedge_changes": "array", "uncertainty": "array", "status": "string"}},
  "register": "journal",
  "text": "The data may indicate a trend toward improvement. The results of the experiment suggests that the method are effective."
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-02",
  "register": "journal",
  "language": "en",
  "status": "success",
  "polished_text": "The data may indicate a trend toward improvement. The results of the experiment suggest that the method is effective.",
  "edits": [
    {"location": "¶1 sent.1", "original": "The data may indicate a trend toward improvement.",
     "revised": "The data may indicate a trend toward improvement.", "type": "no-change",
     "reason": "may 为 2 级限定词，改写会改变主张强度"},
    {"location": "¶1 sent.2", "original": "The results of the experiment suggests that the method are effective.",
     "revised": "The results of the experiment suggest that the method is effective.",
     "type": "grammar", "reason": "主谓一致（results→suggest，method→is）"}
  ],
  "terminology": [], "hedge_changes": [], "uncertainty": []
}
```

## 说明

示意重点：`no-change` 也是条目；只改硬错误；强度不动。真实字段名以 `output_contract` 为准。
