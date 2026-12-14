---
name: figure-export-preflight
description: Export a matplotlib figure to TIFF, PDF or EPS under a requirement file, then measure the written file and emit preflight.json with required/measured/pass per item. Use when a case asks for standards-compliant figure export plus a truthful file check report.
---

# 科研图稿规范导出与预检

## 何时使用

案例给出一份导出要求配置（`file_name`、格式、物理尺寸、分辨率、色彩模式、压缩、字体嵌入、线宽、文件大小上限）和一个提供 `make_figure()` 的作图脚本，要求按规范导出 TIFF/PDF/EPS，并交付一份逐项实测的 `preflight.json`。

## 调用方式（固定三参数）

```bash
python scripts/export_artwork.py <要求.json> <作图脚本.py> <输出目录>
```

入口脚本也可由 `run_case.py` 自动发现输入后调用：

```bash
python scripts/run_case.py --input /input --output /app/output
```

## 产出

| 文件 | 内容 |
|---|---|
| `<file_name>` | 按配置导出的图文件（扩展名与格式字段一致） |
| `preflight.json` | 每项 `required` / `measured` / `pass`，并用 `all_pass` 汇总 |
| `result.json` | `case_id`、产物清单、检查项、来源哈希、不确定性 |

## 处理规则

- 尺寸：先按配置的物理尺寸（mm/cm/in）设置 Figure 画布，再导出；导出后回读像素与 DPI 反推物理尺寸，误差允许 ±0.05 in。
- 位图：TIFF 用 LZW/Deflate 压缩，按配置转换 RGB 或 CMYK，DPI 写入文件头并以有效 DPI 复核。
- 矢量：PDF/EPS 使用 Type 42 字体嵌入（`pdf.fonttype=42`、`ps.fonttype=42`），PDF 另检查页面是否真有可提取文本，避免位图包装成矢量。
- 字号与线宽：配置给出下限时统一抬到下限，避免缩到画幅后被压成不可读。
- 实测优先：`measured` 一律来自打开已写出的文件读取；读不到就写 `not_verified` 并令该项不通过，不编造"已验证"。

## 失败处置

| 情况 | 行为 |
|---|---|
| 缺作图脚本或要求配置 | `status=no_inputs`，不产出空图 |
| 作图脚本无 `make_figure()` | 退回当前 Figure；仍为空则报错退出 1 |
| 格式不支持 | preflight 标记失败，`result.json.status=partial` |
| 无法实测某项（如缺 pymupdf） | 该写 `not_verified`，不冒充通过 |

## 边界

- 只做导出与文件检查，不重新设计图形内容，不做数据再分析。
- 不在第三方软件里实际打开验证时，报告中不声称"已验证某软件兼容"。
- 不靠改文件头 DPI 标签或插值放大冒充原生高分辨率。

## 复算增益（评审/复核用）

```bash
python scripts/ab_audit.py --output /app/output --input /input
```

对任意 Agent 的输出目录都能跑：逐项给出「裸模型常见做法 / 本产物证据 / 判定」，落盘 `ab_audit.json` 与 `ab_audit.md`；测不出的项标 `pass: null`，不算通过。详见证由设计见 `EVIDENCE.md`。
