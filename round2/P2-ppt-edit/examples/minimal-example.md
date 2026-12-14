# 最小调用示例（示意）

输入：`draft.pptx` + `case.json` 中的 `instructions` 列表

```json
{"instructions":["第2页 把「背景」改成「研究背景与缺口」","第3页 补充一条要点：误差线为 SD"]}
```

```bash
python scripts/run_case.py --input . --output ./out
```

示意输出：`deck_edited.pptx`、`deck_v0..vN.pptx`、`edit_log.csv`、`result.json`。

说明：示例只演示指令格式，不是正式案例结果。
