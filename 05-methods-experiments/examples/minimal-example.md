# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-05",
  "output_contract": {"fields": {"methods": "string", "provenance": "array",
                                 "repro_checklist": "object", "gap": "array", "status": "string"}},
  "artifacts": ["config/homogenize.yaml", "logs/run.log", "train.py"]
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-05",
  "status": "partial",
  "methods": "……（12 项逐项交代）",
  "provenance": [{"value": "12000", "unit": "rpm", "source_type": "log",
                  "source_path": "logs/run.log", "locator": "L42"}],
  "repro_checklist": {"environment": "partial", "data": "present", "command": "present",
                      "seed": "absent", "hardware": "partial", "metric_impl": "present"},
  "gap": [{"item": "随机种子", "why_missing": "代码未固定", "impact": "重复性不可控", "action": "补 seed 并重跑"}],
  "uncertainty": []
}
```

## 说明

示意重点：数值必须给来源路径与定位；缺项进 `gap` 而不是补一个数。
