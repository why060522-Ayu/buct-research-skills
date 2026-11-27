# 最小调用示例（示意，非正式案例结果）

> 下面的输入与输出都是**构造的示意片段**，只用于说明接口形状，不冒充任何官方案例的真实结果。

## 输入（`/input/case.json` 节选）

```json
{
  "case_id": "demo-07",
  "output_contract": {"fields": {"source_files": "array", "build_log": "array",
                                 "fix_log": "array", "repro": "object", "status": "string"}},
  "template": "elsarticle",
  "sources": ["main.tex", "refs.bib"]
}
```

## 期望的 `result.json` 形状

```json
{
  "case_id": "demo-07",
  "status": "success",
  "source_files": ["main.tex", "refs.bib"],
  "build_log": [{"round": 1, "command": "latexmk -pdf main.tex", "errors": 3, "undefined_refs": 5},
                {"round": 3, "command": "latexmk -pdf main.tex", "errors": 0, "undefined_refs": 0}],
  "fix_log": [{"file": "main.tex", "line": 88, "root_cause": "缺宏包",
               "message": "Undefined control sequence \\toprule", "fix": "加 booktabs", "evidence": "round2 清零"}],
  "repro": {"distribution": "TeX Live 2023", "engine": "pdflatex", "bib": "biber",
            "command": "latexmk -pdf main.tex", "expected": {"pages": 9, "figures": 5, "refs": 41}}
}
```

## 说明

示意重点：编译轮次可收敛、每条修复有行号与根因、复现要素齐全。
