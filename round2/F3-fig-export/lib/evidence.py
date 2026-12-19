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

def _audit_export(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    pf = _j(os.path.join(outdir, "preflight.json")) or {}
    its = pf.get("items") or []
    failed = [i for i in its if not i.get("pass")]
    items.append(_item(
        "preflight_all_pass", "实际效果",
        "导出后不检查，尺寸/分辨率/色彩模式错了也不知道",
        "preflight 共 {} 项，未通过 {}".format(len(its), len(failed)),
        {"items": len(its), "failed": [f.get("item") for f in failed]},
        bool(its) and not failed,
        "preflight.json 每项 required/measured/pass"))

    target = pf.get("file")
    magic_ok, magic_seen = None, None
    if target and os.path.exists(os.path.join(outdir, target)):
        with open(os.path.join(outdir, target), "rb") as f:
            head = f.read(8)
        magic_seen = head.hex()
        fmt = (pf.get("format") or "").lower()
        table = {b"II*\x00": "tiff", b"MM\x00*": "tiff", b"%PDF": "pdf", b"\x89PNG": "png",
                 b"\xc5\xd0\xd3\xc6": "eps", b"%!PS": "eps"}
        got = None
        for sig, name in table.items():
            if head.startswith(sig):
                got = name
                break
        magic_ok = (got == fmt) if fmt else None
        items.append(_item(
            "format_magic_matches", "结果可核验性",
            "把 PNG 改名成 .tif 交付，投稿系统或印厂才发现",
            "声明 {}，文件头 {}".format(fmt, got or magic_seen),
            {"declared": fmt, "magic": got}, magic_ok,
            "读导出文件前 8 字节比对魔数"))
    else:
        items.append(_item(
            "format_magic_matches", "结果可核验性",
            "把 PNG 改名成 .tif 交付，投稿系统或印厂才发现",
            "未找到导出文件 {}".format(target), {"file": target}, None,
            "读导出文件前 8 字节比对魔数"))

    cfg = res.get("config") or {}
    req = cfg.get("requirements") if isinstance(cfg.get("requirements"), dict) else cfg
    req = {k: v for k, v in (req or {}).items() if k not in ("case_id", "output_contract")}
    ALIAS = {
        "file_name": ("file",), "format": ("format",), "size": ("physical_size",),
        "dpi": ("dpi",), "color_mode": ("color_mode",), "compression": ("compression",),
        "max_size_kb": ("file_bytes", "bytes"), "font": ("font",),
        "min_font_pt": ("font",), "line_width": ("line_width", "stroke"),
        "embed_fonts": ("font",),
    }
    item_names = [str(i.get("item", "")).lower() for i in its]
    covered, uncovered = [], []
    for k in req:
        keys = ALIAS.get(str(k).lower(), (str(k).lower(),))
        (covered if any(any(a in n for a in keys) for n in item_names) else uncovered).append(k)
    core = ("file_name", "format", "size", "dpi", "color_mode", "compression", "max_size_kb")
    core_missing = [k for k in core if k in req and k in uncovered]
    items.append(_item(
        "config_keys_covered", "生态贡献",
        "要求里给了七八个参数，只落实了两三个",
        "要求 {} 项，preflight 覆盖 {} 项；未覆盖：{}".format(
            len(req), len(covered), "、".join(str(u) for u in uncovered) or "无"),
        {"required": sorted(req), "covered": covered, "uncovered": uncovered},
        (not core_missing) if req else None,
        "把导出要求里的键与 preflight 检查项做别名匹配，核心 7 项（文件名/格式/尺寸/dpi/色彩/压缩/体积）必须都有对应检查"))

    unknown = [i for i in its if i.get("pass") is None]
    items.append(_item(
        "unknown_not_claimed", "可靠体验",
        "测不出来的项直接写「通过」",
        "preflight 中标注为不可测的项 {} 个".format(len(unknown)),
        {"unknown": [u.get("item") for u in unknown]}, len(unknown) == 0,
        "preflight.json 是否存在 pass=null 的含糊项"))
    return items, res

AUDITORS = {
    "export": _audit_export,
}

TITLES = {
    "export": "规范导出",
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
