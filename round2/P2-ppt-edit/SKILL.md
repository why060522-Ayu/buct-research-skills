---
name: deck-editing
description: Apply targeted edits to an existing deck while keeping every other page intact, saving one snapshot per step and a before/after log so any round can be rolled back. Use when a case asks to revise, compress or re-target specific slides of an existing presentation.
---

# 学术 PPT 编辑与版本可追溯

## 何时使用

案例给出一份已有 `.pptx` 与若干编辑指令（改某页文字、加一条要点、统一字号、改备注），要求改完仍可编辑、可回退，且不破坏其他页与母版。

## 一条命令

```bash
python scripts/run_case.py --input /input --output /app/output
```

## 产出

| 文件 | 内容 |
|---|---|
| `deck_edited.pptx` | 编辑后的成稿 |
| `deck_v0.pptx` … `deck_vN.pptx` | 每一步的快照，可逐步回退 |
| `edit_log.csv` | 每条指令：目标页、动作、是否命中、改动前后摘要、对应快照 |
| `result.json` | 命中率、页数是否不变、版面问题增量 |

## 处理规则

- **指令解析成三元组**：目标页（"第 N 页"/"slide N"）+ 动作（替换/追加/字号/备注）+ 参数；解析不出目标页时作用于末页并在日志写明。
- **只改目标页**：替换只动命中文本的 run；追加只在目标页正文末尾加一条；字号只改该页；改备注不碰正文。
- **每步留快照**：改一步存一版，`edit_log.csv` 记录对应文件，任何一步可回退。
- **页数不变**：编辑不应删增页；数量变化即判检查失败。

## 自检

编辑前后各跑一次版面审计，比较问题数量：新增越界/溢出即 `status=partial`；命中率不足 100% 时逐条列出未命中的指令，提示核对原文写法。

## 失败处置

| 情况 | 行为 |
|---|---|
| 没有 pptx | `status=no_inputs` |
| 指令未命中 | 记录 `applied=false`，不静默当作成功 |
| 无 soffice | 不声称已做 PDF 渲染验证 |

## 边界

- 不改母版与主题、不重排未指定页面、不新增未要求的页。
- 不把"看起来改好了"当成命中；以文本实际变化为准。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
