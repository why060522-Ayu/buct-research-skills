# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-04",
  "output_contract": {"fields": {"introduction": "string", "related_work_table": "array",
                                 "gap_map": "array", "contribution_map": "array", "status": "string"}},
  "target": "Food Hydrocolloids",
  "materials": {"results": "Fig.1 乳液形貌; Fig.2 体外释放; Table 1 流变参数",
                "method": "酶催化界面交联的凝胶乳液"}
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-04",
  "status": "partial",
  "introduction": "……（四层脉络，每句带引用）",
  "related_work_table": [{"group": "界面吸附型", "work": "Zhang 2021", "core": "蛋白膜负载",
                          "condition": "pH 3–5", "limitation": "胃内解吸", "delta_vs_ours": "共价交联固定"}],
  "gap_map": [{"gap": "界面层胃酸下解吸", "supported_by": ["zhang2021"], "why_open": "未交联",
               "our_approach": "酶催化交联", "evidence": "Fig. 2b"}],
  "contribution_map": [{"contribution": "提出界面交联凝胶乳液", "evidence": "§2.1, Fig. 1"}],
  "uncertainty": []
}
```

## 说明

示意重点：缺口必须由引用推出，贡献必须指到图表。真实字段名以 `output_contract` 为准。
