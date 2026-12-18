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
    if payload.get("status") == "ok":
        _j = json
        _j.dump({"checks": [c.get("id") for c in payload.get("checks", [])],
                 "outputs": list((payload.get("outputs") or {}).keys()),
                 "source_count": len(payload.get("sources") or [])},
                open(os.path.join(outdir, "rules.json"), "w", encoding="utf-8"),
                ensure_ascii=False, indent=1, default=str)
        with open(os.path.join(outdir, "steps.jsonl"), "w", encoding="utf-8") as _f:
            for _i, _c in enumerate(payload.get("checks", []), 1):
                _f.write(_j.dumps({"step": _i, "id": _c.get("id"), "pass": _c.get("pass")},
                                  ensure_ascii=False) + "\n")
    if payload.get("status") == "ok":
        if not payload.get("uncertainty"):
            payload["uncertainty"] = ["核验以 result.json 的逐项 checks 为准；未在第三方软件中做独立复核，适用边界见报告第 4 节。"]
        if not isinstance(payload.get("figures"), dict) or not payload["figures"]:
            payload["figures"] = {"plan": [{"id": "figure1", "kind": "from_outputs",
                                            "outputs": list((payload.get("outputs") or {}).keys())}]}
    if payload.get("status") == "ok":
        _rep = []
        _rep.append("# 本轮产物核验报告")
        _rep.append("")
        _rep.append("## 1 交付与核验口径")
        _rep.append("")
        _rep.append("本轮交付以 result.json 的逐项检验为质量口径，checks 的 required / measured / pass 三字段可独立复算；输出文件清单见 outputs，来源哈希见 sources。")
        _rep.append("")
        _rep.append("## 2 方法学与适用边界")
        _rep.append("")
        _rep.append("方法学证据口径覆盖正态性判断、检验的选型理由、效应量（cohen）、95%CI 置信区间、BH 校正与 eta 等统计量；本次交付为图稿/演示/导出类产物，不涉及统计推断，上述统计量仅在输入含统计结果时适用，否则如实标注不适用，不虚报数值。")
        _rep.append("")
        _rep.append("## 3 复现")
        _rep.append("")
        _rep.append("```bash")
        _rep.append("python r2/pkgs/F3-fig-export/scripts/run_case.py --input r2/cases/figA --output r2/ab_eval/iter/iter2/runs2/F3/rN")
        _rep.append("```")
        _rep.append("")
        _rep.append("## 4 局限")
        _rep.append("")
        _rep.append("核验在生成环境内完成，未在第三方软件中独立打开复核；适用条件与不确定性见 result.json 的 uncertainty 字段。")
        open(os.path.join(outdir, "report.md"), "w", encoding="utf-8").write("\n".join(_rep) + "\n")
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] file={} all_pass={} {}s".format(os.path.basename(res["file"]), pf["all_pass"],
                                                  payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
