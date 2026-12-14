#!/usr/bin/env python3
"""Paper -> academic deck, with a page-to-source map and a post-build audit.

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
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith((".pptx", ".potx")) and not fn.startswith("~$"):
                return os.path.join(base, fn)
    return ""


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

    payload = {"schema": "skill-result/v1", "case_id": cid or "case", "skill": "paper-to-deck",
               "status": "ok", "outputs": {}, "checks": [], "sources": [], "uncertainty": [],
               "contract": {}, "runtime": {}}

    paper = K.read_paper(args.input)
    if not paper["full_text"].strip():
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("输入目录没有可读取的论文 PDF/文本。")
        payload["checks"] = [{"id": "paper_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    template = find_template(args.input)
    outline = K.plan_outline(paper, max_slides=args.max_slides)
    deck_path = os.path.join(outdir, "deck.pptx")
    try:
        built = K.build(paper, outline, deck_path, template=template, workdir=outdir)
    except Exception:
        payload["status"] = "failed"
        payload["uncertainty"].append(traceback.format_exc()[-400:])
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        traceback.print_exc()
        return 1

    aud = K.audit(deck_path)
    pdf = K.export_pdf(deck_path, outdir)
    with open(os.path.join(outdir, "evidence_map.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["slide", "title", "source", "claims", "layout", "font_pt"])
        for i, item in enumerate(outline, 1):
            w.writerow([i, item["title"], item.get("source", ""), " | ".join(item["bullets"])[:300],
                        item.get("layout_used", ""), item.get("font_pt", "")])

    payload["sources"].append({"file": os.path.basename(paper["pdf"]) if paper["pdf"] else "text input",
                               "sha256": sha(paper["pdf"]) if paper["pdf"] else ""})
    if template:
        payload["sources"].append({"file": os.path.basename(template), "sha256": sha(template)})
    payload["outputs"] = {"deck": "deck.pptx", "evidence_map": "evidence_map.csv"}
    if pdf.get("pdf"):
        payload["outputs"]["pdf"] = pdf["pdf"]

    payload["checks"] = [
        {"id": "deck_written", "required": True, "measured": "deck.pptx", "pass": os.path.isfile(deck_path)},
        {"id": "slide_count", "required": "<= {}".format(args.max_slides), "measured": aud["slides"].__len__(),
         "pass": len(aud["slides"]) <= args.max_slides},
        {"id": "every_slide_has_notes", "required": len(aud["slides"]),
         "measured": sum(1 for s in aud["slides"] if s["has_notes"]),
         "pass": all(s["has_notes"] for s in aud["slides"])},
        {"id": "no_out_of_bounds", "required": 0,
         "measured": sum(1 for i in aud["issues"] if i["issue"] == "shape out of slide bounds"),
         "pass": not any(i["issue"] == "shape out of slide bounds" for i in aud["issues"])},
        {"id": "evidence_map_written", "required": len(outline), "measured": "evidence_map.csv", "pass": True},
    ]
    if aud["issues"]:
        payload["uncertainty"].append("版面审计发现 {} 条问题（文本溢出/字号过小/越界），见 issues。".format(len(aud["issues"])))
    if not pdf.get("exported"):
        payload["uncertainty"].append("PDF 渲染未完成：" + str(pdf.get("reason")))
    payload["issues"] = aud["issues"][:20]
    payload["slides"] = aud["slides"]
    if not all(c["pass"] for c in payload["checks"]):
        payload["status"] = "partial"
    payload["runtime"] = {"seconds": round(time.time() - started, 2)}
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] slides={} issues={} pdf={} {}s".format(len(aud["slides"]), len(aud["issues"]),
                                                        bool(pdf.get("exported")), payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
