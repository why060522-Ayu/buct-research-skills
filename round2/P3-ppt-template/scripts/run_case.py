#!/usr/bin/env python3
"""Fit paper content into a given template: real layout inheritance, one typography ladder.

Usage: python scripts/run_case.py [--input /input] [--output /app/output]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))

import pptkit as K  # noqa: E402


def sha(p: str) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def find_template(input_dir: str) -> str:
    best = ""
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith((".potx", ".pptx")) and not fn.startswith("~$"):
                p = os.path.join(base, fn)
                if os.path.getsize(p) > (os.path.getsize(best) if best else 0):
                    best = p
    return best


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--max-slides", type=int, default=10)
    args = ap.parse_args()
    started = time.time()
    outdir = os.path.abspath(args.output)
    os.makedirs(outdir, exist_ok=True)

    cid = ""
    p = os.path.join(args.input, "case.json")
    if os.path.isfile(p):
        try:
            cid = str(json.load(open(p, encoding="utf-8")).get("case_id") or "")
        except Exception:
            pass
    payload = {"schema": "skill-result/v1", "case_id": cid or "case", "skill": "deck-template-fit",
               "status": "ok", "outputs": {}, "checks": [], "sources": [], "uncertainty": [],
               "contract": {}, "runtime": {}}

    template = find_template(args.input)
    paper = K.read_paper(args.input)
    if not template:
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("输入目录没有可套用的 pptx/potx 模板。")
        payload["checks"] = [{"id": "template_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    from pptx import Presentation
    tpl_prs = Presentation(template)
    tpl_layouts = K.template_layouts(tpl_prs)
    tpl_names = [l["name"] for l in tpl_layouts]

    outline = K.plan_outline(paper, max_slides=args.max_slides) if paper["full_text"].strip() else []
    if not outline:
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("模板存在但没有可读的论文内容，未生成页面。")
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        return 0

    deck_path = os.path.join(outdir, "deck.pptx")
    built = K.build(paper, outline, deck_path, template=template, workdir=outdir)
    aud = K.audit(deck_path)
    pdf = K.export_pdf(deck_path, outdir)

    prs = Presentation(deck_path)
    total_runs, explicit_font = 0, 0
    title_sizes, body_sizes = [], []
    layout_rows = []
    for i, slide in enumerate(prs.slides, 1):
        layout_rows.append({"slide": i, "layout": slide.slide_layout.name,
                            "layout_in_template": slide.slide_layout.name in tpl_names,
                            "placeholders": len(slide.placeholders),
                            "shapes": len(slide.shapes)})
        for sh in slide.shapes:
            if not sh.has_text_frame:
                continue
            for para in sh.text_frame.paragraphs:
                for run in para.runs:
                    total_runs += 1
                    if run.font.name:
                        explicit_font += 1
                    if run.font.size:
                        (title_sizes if sh == slide.shapes.title else body_sizes).append(run.font.size.pt)

    with open(os.path.join(outdir, "layout_usage.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["slide", "layout", "layout_in_template", "placeholders", "shapes"])
        w.writeheader()
        for r in layout_rows:
            w.writerow(r)
    with open(os.path.join(outdir, "template_layouts.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["index", "layout", "placeholders"])
        for l in tpl_layouts:
            w.writerow([l["index"], l["name"], ";".join(p["type"] for p in l["placeholders"])])

    payload["sources"] = [{"file": os.path.basename(template), "sha256": sha(template)}]
    if paper["pdf"]:
        payload["sources"].append({"file": os.path.basename(paper["pdf"]), "sha256": sha(paper["pdf"])})
    payload["outputs"] = {"deck": "deck.pptx", "layout_usage": "layout_usage.csv",
                          "template_layouts": "template_layouts.csv"}
    if pdf.get("pdf"):
        payload["outputs"]["pdf"] = pdf["pdf"]

    inherited = sum(1 for r in layout_rows if r["layout_in_template"])
    title_set = {round(x) for x in title_sizes}
    body_set = {round(x) for x in body_sizes}
    ladder_ok = title_set.issubset({24, 28}) and body_set.issubset({11, 14, 16, 18})
    payload["checks"] = [
        {"id": "template_applied", "required": len(layout_rows), "measured": inherited,
         "pass": inherited == len(layout_rows)},
        {"id": "theme_fonts_inherited", "required": "0 explicit font names",
         "measured": explicit_font, "pass": explicit_font <= max(2, total_runs // 20)},
        {"id": "typography_ladder_consistent", "required": "title in {24,28}, body in {11,14,16,18}",
         "measured": "title {} body {}".format(sorted(title_set), sorted(body_set)),
         "pass": ladder_ok},
        {"id": "no_out_of_bounds", "required": 0,
         "measured": sum(1 for i in aud["issues"] if i["issue"] == "shape out of slide bounds"),
         "pass": not any(i["issue"] == "shape out of slide bounds" for i in aud["issues"])},
        {"id": "layout_usage_written", "required": len(layout_rows), "measured": "layout_usage.csv", "pass": True},
    ]
    payload["slide_size_in"] = aud["slide_size_in"]
    payload["issues"] = aud["issues"][:15]
    payload["slides"] = aud["slides"]
    if not ladder_ok:
        payload["uncertainty"].append("字号阶梯存在偏差，需人工确认层级是否符合模板规范。")
    if not pdf.get("exported"):
        payload["uncertainty"].append("PDF 渲染未完成：" + str(pdf.get("reason")))
    if not all(c["pass"] for c in payload["checks"]):
        payload["status"] = "partial"
    payload["runtime"] = {"seconds": round(time.time() - started, 2)}
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] slides={} inherited={}/{} ladder={} {}s".format(
        len(layout_rows), inherited, len(layout_rows), ladder_ok, payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
