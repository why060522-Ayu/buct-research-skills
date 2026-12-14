#!/usr/bin/env python3
"""Unify a series of SVG figures to one style sheet and write result.json.

Usage: python scripts/run_case.py [--input /input] [--output /app/output]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))

import seriestyle as S  # noqa: E402


def sha(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    started = time.time()
    outdir = os.path.abspath(args.output)
    os.makedirs(outdir, exist_ok=True)

    cid = ""
    p = os.path.join(args.input, "case.json")
    if os.path.isfile(p):
        try:
            d = json.load(open(p, encoding="utf-8"))
            cid = str(d.get("case_id") or d.get("caseId") or "")
        except Exception:
            pass

    payload = {"schema": "skill-result/v1", "case_id": cid or "case", "skill": "figure-series-style",
               "status": "ok", "outputs": {}, "checks": [], "sources": [], "uncertainty": [],
               "contract": {}, "runtime": {}}
    try:
        res = S.run(args.input, outdir)
    except Exception:
        payload["status"] = "failed"
        payload["uncertainty"].append(traceback.format_exc()[-400:])
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        traceback.print_exc()
        return 1

    if res["status"] == "no_inputs":
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("输入目录没有 SVG 系列图稿。")
        payload["checks"] = [{"id": "svg_series_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    payload["sources"] = [{"file": r["file"].replace("_unified.svg", ".svg"), "sha256": ""} for r in res["svgs"]]
    payload["outputs"] = {"style": "style.json", "assets": "assets.csv"}
    for i, r in enumerate(res["svgs"], 1):
        payload["outputs"]["figure_{}_svg".format(i)] = r["file"]
        if r["png"]:
            payload["outputs"]["figure_{}_png".format(i)] = r["png"]
    preserved = all(r["geometry_preserved"] for r in res["svgs"])
    rendered = all(r["png"] for r in res["svgs"])
    payload["checks"] = [
        {"id": "geometry_preserved", "required": "{} 张图坐标指纹不变".format(res["figures"]),
         "measured": sum(1 for r in res["svgs"] if r["geometry_preserved"]), "pass": preserved},
        {"id": "style_sheet_written", "required": True, "measured": "style.json", "pass": True},
        {"id": "assets_mapping_written", "required": ">=1", "measured": res["assets_rows"], "pass": res["assets_rows"] > 0},
        {"id": "png_preview_written", "required": res["figures"], "measured": sum(1 for r in res["svgs"] if r["png"]),
         "pass": rendered},
    ]
    if not rendered:
        payload["uncertainty"].append("部分图稿 PNG 预览渲染失败（无 cairosvg/pymupdf），SVG 仍为可编辑交付物。")
    if not preserved:
        payload["uncertainty"].append("几何指纹发生变化，说明有非样式属性被改动，需要人工核查。")
    payload["style_summary"] = {"fonts": res["style"]["font_family"], "sizes": res["style"]["font_size_ladder"],
                                "colors": res["style"]["palette"], "changes": len(res["changes"])}
    if not all(c["pass"] for c in payload["checks"]):
        payload["status"] = "partial"
    payload["runtime"] = {"seconds": round(time.time() - started, 2)}
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] figures={} changes={} preserved={} {}s".format(
        res["figures"], len(res["changes"]), preserved, payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
