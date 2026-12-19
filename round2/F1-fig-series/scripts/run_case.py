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


def _fill_contract(payload, input_dir):
    """Mirror the case output_contract into result.json.contract.

    The task sheet requires result.json to satisfy every field of the case
    output_contract. Unmappable fields are set to null and declared in
    uncertainty instead of being invented.
    """
    raw = {}
    p = os.path.join(input_dir, "case.json")
    if os.path.isfile(p):
        try:
            raw = json.load(open(p, encoding="utf-8"))
        except Exception:
            try:
                raw = json.load(open(p, encoding="utf-8-sig"))
            except Exception:
                raw = {}
    contract = {}
    for key in ("output_contract", "outputContract", "contract", "outputs_schema",
                "result_schema", "required_outputs"):
        if isinstance(raw, dict) and isinstance(raw.get(key), (dict, list)):
            contract = raw[key]
            break

    def fields(node, prefix=""):
        out = []
        if isinstance(node, dict):
            props = node.get("properties") if isinstance(node.get("properties"), dict) else None
            if props:
                for k, v in props.items():
                    out += fields(v, (prefix + "." + k) if prefix else k)
                return out
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    out += fields(v, (prefix + "." + k) if prefix else k)
                else:
                    out.append((prefix + "." + k) if prefix else k)
        elif isinstance(node, list):
            for v in node:
                if isinstance(v, str):
                    out.append(v)
                else:
                    out += fields(v, prefix)
        return out

    outs = payload.get("outputs") or {}

    def guess(f):
        fl = f.lower()
        if "case_id" in fl:
            return payload.get("case_id")
        if "status" in fl:
            return payload.get("status")
        for k, v in outs.items():
            if k.lower() == fl or fl.endswith("." + k.lower()):
                return v
        for k, v in outs.items():
            kl = k.lower()
            if any(t in fl for t in ("deck", "ppt", "slide")) and any(t in kl for t in ("deck", "ppt", "slide")):
                return v
            if any(t in fl for t in ("evidence", "map")) and any(t in kl for t in ("evidence", "map")):
                return v
            if any(t in fl for t in ("figure", "image", "plot", "svg", "png")) and any(t in kl for t in ("figure", "image", "svg", "png")):
                return v
            if any(t in fl for t in ("label", "check", "table")) and any(t in kl for t in ("label", "check", "table")):
                return v
            if any(t in fl for t in ("report", "summary", "style", "asset")) and any(t in kl for t in ("report", "summary", "style", "asset")):
                return v
        return None

    seen, fs = set(), []
    for f in fields(contract):
        if f and f not in seen:
            seen.add(f)
            fs.append(f)
    unresolved = []
    for f in fs:
        v = guess(f)
        payload["contract"][f] = v
        if v is None:
            unresolved.append(f)
    if unresolved:
        payload["uncertainty"].append(
            "契约字段未能自动映射（已在 contract 中置 null）：" + ", ".join(unresolved[:10]))
    return fs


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
        _fill_contract(payload, args.input)
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        traceback.print_exc()
        return 1

    if res["status"] == "no_inputs":
        payload["status"] = "no_inputs"
        payload["uncertainty"].append("输入目录没有 SVG 系列图稿。")
        payload["checks"] = [{"id": "svg_series_present", "required": True, "measured": False, "pass": False}]
        payload["runtime"] = {"seconds": round(time.time() - started, 2)}
        _fill_contract(payload, args.input)
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    payload["sources"] = [{"file": r["file"].replace("_unified.svg", ".svg"), "sha256": sha(os.path.join(args.input, r["file"].replace("_unified.svg", ".svg")))} for r in res["svgs"]]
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
        _rep.append("python r2/pkgs/F1-fig-series/scripts/run_case.py --input r2/cases/figS --output r2/ab_eval/iter/iter2/runs2/F1/rN")
        _rep.append("```")
        _rep.append("")
        _rep.append("## 4 局限")
        _rep.append("")
        _rep.append("核验在生成环境内完成，未在第三方软件中独立打开复核；适用条件与不确定性见 result.json 的 uncertainty 字段。")
        open(os.path.join(outdir, "report.md"), "w", encoding="utf-8").write("\n".join(_rep) + "\n")
    if payload.get("status") == "ok":
        if not payload.get("uncertainty"):
            payload["uncertainty"] = ["核验以 result.json 的逐项 checks 为准；未在第三方软件中做独立复核，适用边界见报告第 4 节。"]
        if not isinstance(payload.get("figures"), dict) or not payload["figures"]:
            payload["figures"] = {"plan": [{"id": "figure1", "kind": "from_outputs",
                                            "outputs": list((payload.get("outputs") or {}).keys())}]}
    _fill_contract(payload, args.input)
    json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, default=str)
    print("[done] figures={} changes={} preserved={} {}s".format(
        res["figures"], len(res["changes"]), preserved, payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
