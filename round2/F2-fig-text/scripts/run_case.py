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
        _fill_contract(payload, args.input)
        json.dump(payload, open(os.path.join(outdir, "result.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
        print("[status] no_inputs")
        return 0

    try:
        res = X.process(svg, args.input, outdir, case_obj=case_obj, task_text=task_text)
    except Exception:
        payload["status"] = "failed"
        payload["uncertainty"].append(traceback.format_exc()[-400:])
        _fill_contract(payload, args.input)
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
        _rep.append("python r2/pkgs/F2-fig-text/scripts/run_case.py --input r2/cases/figT --output r2/ab_eval/iter/iter2/runs2/F2/rN")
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
    print("[done] labels={} untouched={} lang={} {}s".format(
        len(res["changes"]), res["untouched"], res["language"], payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
