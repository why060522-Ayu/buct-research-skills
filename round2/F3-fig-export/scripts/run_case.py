#!/usr/bin/env python3
"""Discover the case inputs, export the figure, and write result.json.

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

import figexport as F  # noqa: E402


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def case_meta(input_dir: str):
    cid, contract, task = "", {}, ""
    for name in ("case.json",):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                cid = str(d.get("case_id") or d.get("caseId") or d.get("id") or "")
                contract = d.get("output_contract") or d.get("outputContract") or {}
            except Exception:
                pass
    for name in ("task.md", "TASK.md"):
        p = os.path.join(input_dir, name)
        if os.path.isfile(p):
            task = open(p, encoding="utf-8", errors="replace").read()
    return cid or os.path.basename(os.path.abspath(input_dir)) or "case", contract, task


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    args = ap.parse_args()
    started = time.time()
    outdir = os.path.abspath(args.output)
    os.makedirs(outdir, exist_ok=True)

    cid, contract, task = case_meta(args.input)
    cfg_path, cfg = F.find_config(args.input)
    script = F.find_script(args.input)

    payload = {"schema": "skill-result/v1", "case_id": cid, "skill": "figure-export-preflight",
               "status": "ok", "outputs": {}, "checks": [], "sources": [], "uncertainty": [],
               "contract": {}, "runtime": {}}

    if not script or not cfg_path:
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("未找到作图脚本或导出要求配置：script={} config={}".format(bool(script), bool(cfg_path)))
        payload["checks"] = [{"id": "inputs_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    try:
        res = F.run(cfg_path, script, outdir)
    except Exception:
        payload["status"] = "failed"
        payload["uncertainty"].append(traceback.format_exc()[-500:])
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        traceback.print_exc()
        return 1

    pf = res["preflight"]
    payload["sources"] = [
        {"file": os.path.basename(cfg_path), "sha256": sha(cfg_path)},
        {"file": os.path.basename(script), "sha256": sha(script)},
    ]
    payload["outputs"] = {"figure": os.path.basename(res["file"]), "preflight": "preflight.json"}
    payload["config"] = cfg if isinstance(cfg, dict) else {}
    payload["checks"] = [{"id": i["item"], "required": i["required"], "measured": i["measured"],
                          "pass": i["pass"], "note": i.get("note", "")} for i in pf["items"]]
    if not pf["all_pass"]:
        payload["status"] = "partial"
        payload["uncertainty"].append("以下检查项未通过：" + "、".join(i["item"] for i in pf["items"] if not i["pass"]))
    if pf["items"] and any(i["item"] == "fonts_embedded" for i in pf["items"]):
        payload["uncertainty"].append("字体嵌入状态由文件内部结构读取，未在第三方软件中打开验证。")
    for key in ("figure", "preflight"):
        if key in contract or any(key in str(k).lower() for k in (contract or {})):
            payload["contract"][key] = payload["outputs"].get(key)
    payload["runtime"] = {"seconds": round(time.time() - started, 2)}
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] file={} all_pass={} {}s".format(os.path.basename(res["file"]), pf["all_pass"],
                                                  payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
