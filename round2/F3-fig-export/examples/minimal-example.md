# 最小调用示例（示意）

输入：`req.json`（file_name/format/size/dpi/compression）+ `plot_case.py`（含 `make_figure()`）

```bash
python scripts/export_artwork.py req.json plot_case.py ./out
```

示意输出：`fig1.tiff`（600 dpi、LZW、180×120 mm）与 `preflight.json`：

```json
{"file":"fig1.tiff","items":[{"item":"dpi","required":600,"measured":600.0,"pass":true}],"all_pass":true}
```

说明：数值为示意，正式判定以实测文件为准。
