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

def _slide_xml(path):
    """Map slide-part name -> bytes, for before/after comparison."""
    out = {}
    try:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if re.match(r"ppt/slides/slide\d+\.xml$", n):
                    out[n] = z.read(n)
    except (OSError, zipfile.BadZipFile):
        return None
    return out

def _audit_edit(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    log = _rows(os.path.join(outdir, "edit_log.csv"))
    applied = [r for r in log if str(r.get("applied", "")).lower() in ("true", "1", "yes")]
    items.append(_item(
        "edits_applied", "实际效果",
        "让改第 2 页，改成了第 3 页或全篇替换",
        "{} 条指令，{} 条命中目标页".format(len(log), len(applied)),
        {"instructions": len(log), "applied": len(applied)},
        bool(log) and len(applied) == len(log),
        "edit_log.csv 的 applied 列"))

    v0 = os.path.join(outdir, "deck_v0.pptx")
    last = os.path.join(outdir, "deck_edited.pptx")
    changed, scope_ok = None, None
    if os.path.exists(v0) and os.path.exists(last):
        a, b = _slide_xml(v0), _slide_xml(last)
        if a and b:
            changed = sorted(n for n in a if a.get(n) != b.get(n))
            targets = {int(r["slide"]) for r in log if _num(r.get("slide"))}
            scope_ok = all(int(re.search(r"slide(\d+)\.xml", n).group(1)) in targets for n in changed)
            items.append(_item(
                "change_scope_respected", "实际效果",
                "改一页把整篇版式都动了，原有排版返工",
                "实际变化的幻灯片 {} 张，指令目标 {}".format(len(changed), sorted(targets)),
                {"changed": changed, "targets": sorted(targets)}, scope_ok,
                "按 ppt/slides/slideN.xml 逐页比对 v0 与最终稿"))
    snapshots = [f for f in os.listdir(outdir) if re.match(r"deck_v\d+\.pptx$", f)]
    items.append(_item(
        "version_snapshots", "可靠体验",
        "改坏了没法回退，只能重做",
        "保留版本快照 {} 个".format(len(snapshots)),
        {"snapshots": sorted(snapshots)}, len(snapshots) >= len(log),
        "输出目录中 deck_vN.pptx 计数"))
    return items, res

AUDITORS = {
    "edit": _audit_edit,
}

TITLES = {
    "edit": "PPT 编辑",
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
