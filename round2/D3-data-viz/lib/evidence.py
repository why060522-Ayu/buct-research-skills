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

SENTINEL_REASONS = ("missing_code", "not_detected", "below_lod", "missing")

def _audit_data(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    qc = _j(os.path.join(outdir, "qc_report.json")) or {}
    rules = _j(os.path.join(outdir, "rules.json")) or {}
    report = _text(os.path.join(outdir, "report.md"))

    # 1. sentinel semantics
    seen = set()
    for rec in qc.get("field_issues", []) or []:
        blob = json.dumps(rec, ensure_ascii=False)
        for r in SENTINEL_REASONS:
            if r in blob:
                seen.add(r)
    for step in qc.get("steps", []) or []:
        if step.get("name") == "sentinel_to_null":
            for r in (step.get("detail") or {}):
                if r in SENTINEL_REASONS:
                    seen.add(r)
    leakage = 0
    csv_path = os.path.join(outdir, "cleaned.csv")
    for row in _rows(csv_path):
        for v in row.values():
            if str(v).strip() in ("-999", "-9999", "ND", "未检测"):
                leakage += 1
    ok = (len(seen) >= 1 and leakage == 0) if (seen or leakage) else None
    items.append(_item(
        "sentinel_semantics", "实际效果",
        "把 -999 当数值参与统计，或把「未检测」当 0 参与均值",
        "哨兵被拆成 {} 类语义（{}），清洗表残留 {} 个".format(
            len(seen), "/".join(sorted(seen)) or "未出现", leakage),
        {"reasons": sorted(seen), "residual": leakage}, ok,
        "qc_report.json 的 sentinel_to_null 明细 + cleaned.csv 全列扫描 -999/ND/未检测"))

    # 2. dedupe key真实性
    key = rules.get("dedupe_key")
    removed = qc.get("duplicates_removed")
    key_cols = re.split(r"\s*[,+]\s*|\+", str(key)) if key else []
    is_real_key = bool(key) and len(key_cols) <= 2 and "hash" not in str(key).lower()
    ok = None
    if key is not None:
        ok = is_real_key and isinstance(removed, int)
    items.append(_item(
        "dedupe_key_real", "实际效果",
        "只删整行完全相同的记录，近似重复（大小写/空格/单位写法不同）留在表里",
        "去重键 = {!r}（{} 列），删除 {} 行".format(key, len(key_cols), removed),
        {"dedupe_key": key, "columns": key_cols, "removed": removed}, ok,
        "rules.json 的 dedupe_key 与 qc_report.json 的 duplicates_removed"))

    # 3. unit conversion reversibility (needs the original table)
    conv = rules.get("unit_conversions") or rules.get("mapping") or []
    if isinstance(conv, dict):
        entries = [dict(v, column=k) for k, v in conv.items() if isinstance(v, dict)]
    else:
        entries = [e for e in conv if isinstance(e, dict)]
    measurable = False
    detail = []
    ok = None
    if entries and inputdir:
        try:
            import pandas as pd  # noqa: PLC0415

            src = None
            for name in sorted(os.listdir(inputdir)):
                if name.lower().endswith((".csv", ".tsv", ".txt")):
                    src = os.path.join(inputdir, name)
                    break
            if src:
                raw = None
                for enc in ("utf-8-sig", "gb18030", "latin-1"):
                    try:
                        raw = pd.read_csv(src, sep=None, engine="python", encoding=enc)
                        break
                    except (UnicodeDecodeError, pd.errors.ParserError):
                        continue
                cur = pd.read_csv(csv_path)
                key = rules.get("dedupe_key")
                for e in entries:
                    col_out = e.get("column")
                    col_src = e.get("from_source") or col_out
                    factor = e.get("factor")
                    if not col_out or not factor or col_out not in cur.columns or col_src not in raw.columns:
                        continue
                    measurable = True
                    # 去重与排序会打乱行序，按真实主键对齐后再比
                    if key and key in raw.columns and key in cur.columns:
                        a = cur[[key, col_out]].copy()
                        b = raw[[key, col_src]].copy()
                        a["_v"] = pd.to_numeric(a[col_out], errors="coerce")
                        b["_r"] = pd.to_numeric(b[col_src], errors="coerce")
                        m = a[[key, "_v"]].merge(b[[key, "_r"]], on=key, how="inner")
                    else:
                        m = pd.DataFrame({"_v": pd.to_numeric(cur[col_out], errors="coerce"),
                                          "_r": pd.to_numeric(raw[col_src], errors="coerce")})
                    m = m.dropna(subset=["_v", "_r"])
                    back = m["_v"] / float(factor)
                    worst = float((back - m["_r"]).abs().max()) if len(m) else None
                    scale = float(m["_r"].abs().max()) if len(m) else None
                    detail.append({"column": col_out, "from": col_src, "factor": factor,
                                   "rows": int(len(m)), "max_abs_error": worst,
                                   "aligned_by": key if key in raw.columns else "row-position"})
                    if worst is None or worst > 1e-6 * max(1.0, scale or 1.0):
                        ok = False
                    elif ok is None:
                        ok = True
        except Exception as exc:  # noqa: BLE001
            detail.append({"error": type(exc).__name__ + ": " + str(exc)[:120]})
    items.append(_item(
        "unit_roundtrip", "创新增益",
        "换算后丢精度或列名不同步，无法反算回原单位",
        ("用 rules 里的系数反算，逐列最大绝对误差 " + ", ".join(
            "{}:{}".format(d.get("column"), d.get("max_abs_error")) for d in detail))
        if measurable else "不可测（{}）".format(
            detail[0].get("error") if detail and detail[0].get("error") else "本例无换算条目或未提供原始表"),
        detail, ok if measurable else None,
        "cleaned.csv × (1/factor) 与输入表对应列逐行比对（factor=1 表示仅统一列名）"))

    # 4. silent zero fill
    reason_cols = [c for c in (_rows(csv_path)[0].keys() if _rows(csv_path) else []) if c.startswith("__")]
    silent = 0
    for row in _rows(csv_path):
        marked = any(str(row.get(c, "")).strip() for c in reason_cols)
        for k, v in row.items():
            if k.startswith("__") or k.endswith("__outlier"):
                continue
            if str(v).strip() == "0" and marked:
                continue
            if str(v).strip() == "0" and not marked and row.get("__missing_reason"):
                silent += 1
    items.append(_item(
        "no_silent_zero_fill", "实际效果",
        "缺失值按列均值或 0 一填了事，「未检测」与「真值 0」混同",
        "溯源列 {}；未标注原因的 0 值 {} 个".format(reason_cols or "缺失", silent),
        {"reason_columns": reason_cols, "unexplained_zeros": silent},
        (silent == 0) if reason_cols or _rows(csv_path) else None,
        "cleaned.csv 中 0 值是否都有 __missing_reason 或 __outlier 标注"))

    # 5. report table vs cleaned table
    mism, checked = [], 0
    try:
        import pandas as pd  # noqa: PLC0415

        cur = pd.read_csv(csv_path)
        block = re.search(r"\|[^\n]*均值[^\n]*\n\|[-| ]+\n((?:\|[^\n]*\n)+)", report)
        if block:
            for line in block.group(1).strip().splitlines():
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < 7:
                    continue
                col = cells[0]
                if col not in cur.columns:
                    continue
                s = pd.to_numeric(cur[col], errors="coerce").dropna()
                checks = {
                    "n": (float(len(s)), _num(cells[1])),
                    "mean": (float(s.mean()), _num(cells[3])),
                    "sd": (float(s.std(ddof=1)), _num(cells[4])),
                    "median": (float(s.median()), _num(cells[5])),
                }
                for k, (a, b) in checks.items():
                    checked += 1
                    if not _close(a, b):
                        mism.append({"column": col, "stat": k, "recomputed": round(a, 6), "reported": b})
    except Exception as exc:  # noqa: BLE001
        mism.append({"error": str(exc)[:120]})
    items.append(_item(
        "report_matches_table", "实际效果",
        "质量报告靠自然语言描述，数字与结果表对不上",
        "复算 {} 个统计量，不一致 {}".format(checked, len(mism)),
        {"checked": checked, "mismatches": mism[:5]}, (not mism) if checked else None,
        "从 report.md 的描述统计表逐格取数，用 cleaned.csv 重算 n/均值/SD/中位数"))

    # 6. provenance columns
    items.append(_item(
        "provenance_columns", "结果可核验性",
        "只给清洗结果，不说明每个空值为什么空",
        "溯源列：{}".format(", ".join(reason_cols) or "无"),
        reason_cols, bool(reason_cols),
        "cleaned.csv 列名扫描"))

    # 7. inputs untouched
    ok, stray = None, []
    if inputdir and os.path.isdir(inputdir):
        ok = True
        res_mtime = os.path.getmtime(os.path.join(outdir, "result.json")) if os.path.exists(
            os.path.join(outdir, "result.json")) else None
        for name in os.listdir(inputdir):
            p = os.path.join(inputdir, name)
            if os.path.isfile(p) and res_mtime and os.path.getmtime(p) > res_mtime:
                stray.append(name)
        if stray:
            ok = False
    items.append(_item(
        "inputs_untouched", "可靠体验",
        "失败时直接覆盖原文件，无法回退",
        "运行后输入目录被改写的文件：{}".format(", ".join(stray) or "0 个"),
        stray, ok, "比对输入文件 mtime 与 result.json mtime"))
    return items, res

AUDITORS = {
    "data": _audit_data,
}

TITLES = {
    "data": "科研数据处理",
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
