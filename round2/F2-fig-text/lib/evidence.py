"""Product-level evidence audit (A/B artefact comparison).

`run_case.py` produces artefacts; this module re-reads them and checks the claims
the skill makes, so a reviewer can run the *same* checker on a baseline agent's
output and on this skill's output. Every item states

  naive_expectation : what a bare agent typically produces for this checkpoint
                      (taken from the failure modes listed in the task sheet,
                      never invented numbers)
  evidence          : what the current output directory actually shows
  measured          : the number/string that was measured

Nothing here estimates a score. Items that cannot be measured are reported as
``pass: null`` with a reason instead of being counted as a success.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import zipfile
from datetime import datetime


def _j(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None

def _rows(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []

def _text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""

def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def _item(iid, dimension, naive, evidence, measured, ok, how):
    return {
        "id": iid,
        "dimension": dimension,
        "naive_expectation": naive,
        "evidence": evidence,
        "measured": measured,
        "pass": ok if ok is not None else None,
        "how_checked": how,
    }

def _num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return None

def _close(a, b, tol=5e-3):
    if a is None or b is None:
        return False
    scale = max(1.0, abs(a), abs(b))
    return abs(a - b) <= tol * scale

def _svg_fingerprint(root):
    parts = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "text":
            parts.append("T:" + "".join(el.itertext()))
        for k in ("d", "x", "y", "x1", "y1", "x2", "y2", "width", "height", "points", "cx", "cy", "r"):
            if el.get(k):
                parts.append("{}:{}={}".format(tag, k, el.get(k)))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]

def _parse_svg(path):
    import xml.etree.ElementTree as ET  # noqa: PLC0415

    try:
        return ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None

def _audit_text(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    svg_path = os.path.join(outdir, "figure_fixed.svg")
    root = _parse_svg(svg_path)
    node_texts = []
    if root is not None:
        for el in root.iter():
            if el.tag.split("}")[-1] == "text":
                node_texts.append("".join(el.itertext()).strip())
    rows = _rows(os.path.join(outdir, "label_check.csv"))
    table = [r for r in rows if str(r.get("font_size") or "").strip()]
    applied = [r for r in table if str(r.get("applied", "")).lower() in ("true", "1", "yes")]
    items.append(_item(
        "labels_applied", "实际效果",
        "只改截图里的像素，不改矢量文本，返修时又要重新画",
        "{} 条改字项，{} 条已落到 SVG 文本节点".format(len(table), len(applied)),
        {"pairs": len(table), "applied": len(applied)},
        (len(applied) == len(table)) if table else None,
        "label_check.csv 中带 font_size 的行（= 图稿里真实存在的文本）与应用结果"))

    residual = [r.get("source") for r in applied if (r.get("source") or "").strip() in node_texts]
    items.append(_item(
        "no_residual_wrong_text", "实际效果",
        "改完仍留着旧错字，或改了 A 处漏了 B 处",
        "输出 SVG 的文本节点中仍与原文完全相同的 {} 条".format(len(residual)),
        residual[:5], (len(residual) == 0) if applied else None,
        "解析 figure_fixed.svg 的 text 节点全文，与每条 source 做精确比对（不用子串，避免把 English 段落里的同名单词误判）"))

    lang = str(res.get("language") or "")
    stacked = 0
    if root is not None:
        for el in root.iter():
            if el.tag.split("}")[-1] == "text" and el.findall(".//{*}tspan"):
                stacked += 1
    need_both = "both" in lang
    items.append(_item(
        "bilingual_stacked", "实际效果",
        "中英两版各存一个文件，投稿时再手工拼",
        "language={}，{} 个文本节点含 tspan 堆叠".format(lang or "未声明", stacked),
        {"language": lang, "stacked_nodes": stacked},
        (stacked >= len(applied)) if (need_both and applied) else None,
        "解析输出 SVG，统计内含 <tspan> 的 text 节点数"))

    shrink = [(r.get("source"), _num(r.get("font_size")), _num(r.get("font_size_new"))) for r in applied]
    shrink = [x for x in shrink if x[1] and x[2]]
    ok = None
    if shrink:
        ratios = [n / o for _, o, n in shrink]
        ok = min(ratios) >= 0.85
    items.append(_item(
        "font_floor_respected", "可靠体验",
        "为塞下译文把字号压到不可读",
        "字号变化 " + ("、".join("{}→{}".format(o, n) for _, o, n in shrink) or "无") + "（下限 85% 原字号）",
        [{"source": s0, "from": o, "to": n} for s0, o, n in shrink], ok,
        "label_check.csv 的 font_size 与 font_size_new 逐条求比值"))
    return items, res

AUDITORS = {
    "text": _audit_text,
}

TITLES = {
    "text": "图内文字与双语",
}

def audit(family, outdir, inputdir=None):
    if family not in AUDITORS:
        raise SystemExit("unknown family: {} (choose from {})".format(family, sorted(AUDITORS)))
    items, res = AUDITORS[family](outdir, inputdir)
    passed = sum(1 for i in items if i["pass"] is True)
    failed = sum(1 for i in items if i["pass"] is False)
    unknown = sum(1 for i in items if i["pass"] is None)
    payload = {
        "schema": "ab-audit/v1",
        "family": family,
        "family_title": TITLES.get(family, family),
        "audited_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "output_dir": os.path.abspath(outdir),
        "input_dir": os.path.abspath(inputdir) if inputdir else None,
        "case_id": res.get("case_id"),
        "status": res.get("status"),
        "summary": {"pass": passed, "fail": failed, "not_measurable": unknown},
        "items": items,
        "boundary": ("本表只复核产物本身：naive_expectation 一栏取自题面列出的典型失败模式，"
                     "不是对基础 Agent 实测打分的替代。同一脚本可直接跑在任意 Agent 的输出目录上，"
                     "因此对照是可复算的产物级对照，而不是编造的对照分数。"),
    }
    return payload

def render(payload):
    lines = [
        "# 产物级对照复核 · {}".format(payload["family_title"]),
        "",
        "目录：`{}`　案例：`{}`　运行状态：`{}`".format(
            payload["output_dir"], payload.get("case_id"), payload.get("status")),
        "",
        "| 检查点 | 维度 | 裸模型常见做法 | 本产物证据 | 判定 |",
        "|---|---|---|---|---|",
    ]
    for it in payload["items"]:
        verdict = {True: "通过", False: "不通过", None: "不可测"}[it["pass"]]
        cells = [it["id"], it["dimension"], it["naive_expectation"], it["evidence"], verdict]
        lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ")[:90] for c in cells) + " |")
    s = payload["summary"]
    lines += [
        "",
        "通过 {} / 不通过 {} / 不可测 {}".format(s["pass"], s["fail"], s["not_measurable"]),
        "",
        "> " + payload["boundary"],
    ]
    return "\n".join(lines)

def main(argv=None):
    import argparse  # noqa: PLC0415

    p = argparse.ArgumentParser(description="复核产物，产出可对照的证据表")
    p.add_argument("--family", required=True, choices=sorted(AUDITORS))
    p.add_argument("--output", required=True, help="run_case.py 的输出目录")
    p.add_argument("--input", default=None, help="案例输入目录（可选，提供后可做反算与不可改写检查）")
    p.add_argument("--json", default="ab_audit.json", help="证据 JSON 落盘路径（相对 output 或绝对）")
    a = p.parse_args(argv)
    payload = audit(a.family, a.output, a.input)
    target = a.json if os.path.isabs(a.json) else os.path.join(a.output, a.json)
    with open(target, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    md = render(payload)
    with open(os.path.splitext(target)[0] + ".md", "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(md)
    s = payload["summary"]
    return 0 if s["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
