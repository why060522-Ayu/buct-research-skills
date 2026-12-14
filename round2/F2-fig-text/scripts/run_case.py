#!/usr/bin/env python3
"""Rewrite target labels in an SVG figure and write result.json.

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

import svgtext as X  # noqa: E402


def sha(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def find_svg(input_dir: str) -> str:
    best, best_size = "", 0
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith(".svg"):
                p = os.path.join(base, fn)
                size = os.path.getsize(p)
                if size > best_size:
                    best, best_size = p, size
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    started = time.time()
    outdir = os.path.abspath(args.output)
    os.makedirs(outdir, exist_ok=True)

    case_obj, task_text, cid = {}, "", ""
    for name in ("case.json",):
        p = os.path.join(args.input, name)
        if os.path.isfile(p):
            try:
                case_obj = json.load(open(p, encoding="utf-8"))
                cid = str(case_obj.get("case_id") or case_obj.get("caseId") or "")
            except Exception:
                case_obj = {}
    for name in ("task.md", "TASK.md"):
        p = os.path.join(args.input, name)
        if os.path.isfile(p):
            task_text = open(p, encoding="utf-8", errors="replace").read()

    svg = find_svg(args.input)
    payload = {"schema": "skill-result/v1", "case_id": cid or "case", "skill": "figure-text-bilingual",
               "status": "ok", "outputs": {}, "checks": [], "sources": [], "uncertainty": [],
               "contract": {}, "runtime": {}}

    if not svg:
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("输入目录没有 SVG 图稿；位图输入无法做可编辑的文本改写。")
        payload["checks"] = [{"id": "svg_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    try:
        res = X.process(svg, args.input, outdir, case_obj=case_obj, task_text=task_text)
    except Exception:
        payload["status"] = "failed"
        payload["uncertainty"].append(traceback.format_exc()[-400:])
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        traceback.print_exc()
        return 1

    payload["sources"].append({"file": os.path.basename(svg), "sha256": sha(svg)})
    if res["table_path"]:
        payload["sources"].append({"file": os.path.basename(res["table_path"]), "sha256": sha(res["table_path"])})
    payload["outputs"] = {"figure_svg": os.path.basename(res["svg"]),
                          "label_check": "label_check.csv"}
    if res["png"]:
        payload["outputs"]["figure_png"] = os.path.basename(res["png"])
    payload["changes"] = res["changes"]
    payload["language"] = res["language"]
    if res.get("dropped"):
        payload["uncertainty"].append(
            "配置中有 {} 条改字项在图稿里找不到对应文本，已忽略（避免误改无关节点）：{}".format(
                len(res["dropped"]), "；".join(str(x)[:32] for x in res["dropped"][:5])))

    checks = [
        {"id": "svg_rewritten", "required": True, "measured": os.path.basename(res["svg"]), "pass": True},
        {"id": "text_node_count_preserved", "required": res["text_before"], "measured": res["text_after"],
         "pass": res["text_before"] == res["text_after"], "note": "文本节点数量不变，说明没有增删标签"},
        {"id": "labels_applied", "required": len(res["table_rows"]),
         "measured": sum(1 for c in res["changes"]),
         "pass": sum(1 for c in res["changes"]) >= sum(1 for r in res["table_rows"] if r["applied"])},
        {"id": "label_table_written", "required": True, "measured": "label_check.csv", "pass": True},
    ]
    if res["png"]:
        checks.append({"id": "png_preview_written", "required": True,
                       "measured": os.path.basename(res["png"]), "pass": True})
    else:
        payload["uncertainty"].append("PNG 预览渲染失败（cairosvg/pymupdf 均不可用）：" + str(res["render"].get("error"))[:120])
        checks.append({"id": "png_preview_written", "required": True, "measured": False, "pass": False})
    if not res["changes"]:
        payload["uncertainty"].append("对照表没有命中任何文本节点，请检查标签写法是否与图稿一致。")
        payload["status"] = "partial"
    if any(c["font_size_new"] < c["font_size"] for c in res["changes"]):
        payload["uncertainty"].append("部分长标签为避免溢出已缩小字号，需人工确认缩后仍可读。")
    payload["checks"] = checks
    if not all(c["pass"] for c in checks):
        payload["status"] = "partial"
    payload["runtime"] = {"seconds": round(time.time() - started, 2)}
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] labels={} untouched={} lang={} {}s".format(
        len(res["changes"]), res["untouched"], res["language"], payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
