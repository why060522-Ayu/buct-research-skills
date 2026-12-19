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

def _audit_series(outdir, inputdir):
    items = []
    style = _j(os.path.join(outdir, "style.json")) or {}
    res = _j(os.path.join(outdir, "result.json")) or {}
    unified = [f for f in os.listdir(outdir) if f.endswith("_unified.svg")]
    same, moved = 0, []
    if inputdir:
        files = {f.lower(): os.path.join(inputdir, f) for f in os.listdir(inputdir) if f.lower().endswith(".svg")}
        for out_name in unified:
            stem = out_name[: -len("_unified.svg")].lower()
            src = None
            for k, p in files.items():
                if os.path.splitext(k)[0] == stem:
                    src = p
                    break
            if not src:
                continue
            a, b = _parse_svg(src), _parse_svg(os.path.join(outdir, out_name))
            if a is None or b is None:
                continue
            if _svg_fingerprint(a) == _svg_fingerprint(b):
                same += 1
            else:
                moved.append(out_name)
    items.append(_item(
        "geometry_unchanged", "实际效果",
        "统一风格时顺手改了数据点、轴范围或文本，图与结论不再对应",
        "{} 张输出图坐标+文本指纹与输入一致，不一致 {}".format(same, len(moved)),
        {"same": same, "changed": moved}, (not moved) if same or moved else None,
        "对输入/输出 SVG 计算坐标与文本指纹（不含样式属性）后比对"))

    fams = style.get("font_family")
    pal = style.get("palette") or {}
    items.append(_item(
        "style_single_token", "创新增益",
        "每张图各写各的字体与色值，系列图无法并排看到一起",
        "字体梯 {}；颜色归一 {} 条映射".format(
            fams if isinstance(fams, list) else fams, len(pal) if isinstance(pal, dict) else 0),
        {"font_family": fams, "palette_map": len(pal) if isinstance(pal, dict) else 0},
        bool(fams) and (len(pal) > 0 if isinstance(pal, dict) else False),
        "style.json 的 font_family 与 palette 映射条数"))

    assets = _rows(os.path.join(outdir, "assets.csv"))
    items.append(_item(
        "assets_traceable", "生态贡献",
        "交付一堆图，说不清每张图的源文件与改动",
        "assets.csv 记录 {} 条素材映射".format(len(assets)),
        {"rows": len(assets)}, bool(assets),
        "assets.csv 行数"))
    return items, res

AUDITORS = {
    "series": _audit_series,
}

TITLES = {
    "series": "系列图风格统一",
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
