# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-03",
  "output_contract": {"fields": {"citation_map": "array", "numbering_check": "object",
                                 "merge_log": "array", "verification": "array", "status": "string"}},
  "style": "GB/T 7714",
  "text": "固体脂质纳米粒可显著提高难溶药物的口服生物利用度[3]。本研究采用热熔乳化法制备 SLN[1]。",
  "references": ["[1] 张三, 李四. 热熔乳化法制备固体脂质纳米粒. 药学学报, 2021.", "[3] Zhang S. SLN improve oral bioavailability. Int J Pharm, 2021."]
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-03",
  "status": "success",
  "citation_map": [
    {"sentence_id": "¶1 s1", "ref_key": "zhang2021", "support_type": "primary", "claim": "SLN 提高口服生物利用度", "reason": "原始研究报告 AUC 提升"},
    {"sentence_id": "¶1 s2", "ref_key": "zhangsan2021", "support_type": "method", "claim": "热熔乳化法", "reason": "方法学来源"}
  ],
  "numbering_check": {"max_in_text": 2, "list_count": 2, "missing": [], "duplicated": [], "uncited": []},
  "merge_log": [],
  "verification": [{"ref_key": "zhang2021", "exists": "unverified", "metadata": "partial", "topical_fit": "ok"}],
  "uncertainty": [{"item": "zhang2021", "reason": "离线无法解析 DOI", "suggested_action": "作者补 DOI"}]
}
```

## 说明

示意重点：重排后编号连续、无重复条目时 `merge_log` 为空需说明、离线核验不得写成 verified。
