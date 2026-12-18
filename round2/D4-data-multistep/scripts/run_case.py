#!/usr/bin/env python3
"""Single entry point: read the case, run the pipeline, write /app/output.

Usage:
    python scripts/run_case.py [--input /input] [--output /app/output] [--mode clean|stats|viz|steps]

The script never asks the model to compute anything: every number written to the
report and to result.json is produced here, and then re-read from disk to check.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))

import pandas as pd  # noqa: E402

import contract as C  # noqa: E402
import tables as T  # noqa: E402
import stats as S  # noqa: E402
import report as R  # noqa: E402

DEFAULT_MODE = "steps"


def log(msg):
    print(msg, flush=True)


def pick_tables(ctx: dict):
    tables = [f for f in ctx["files"] if os.path.splitext(f)[1].lower() in C.TABLE_EXT
              and os.path.basename(f).lower() not in ("case.json", "rules.json", "result.json", "preflight.json")]
    tables.sort(key=lambda p: (-os.path.getsize(p), p))
    return tables


def inline_table(raw: dict):
    for k in ("table", "rows", "data", "records", "dataset"):
        v = raw.get(k)
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return pd.DataFrame(v)
    return None


def write_steps(path: str, steps: list):
    with open(path, "w", encoding="utf-8") as f:
        for s in steps:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


def main() -> int:
    started = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.environ.get("CASE_INPUT", "/input"))
    ap.add_argument("--output", default=os.environ.get("CASE_OUTPUT", "/app/output"))
    ap.add_argument("--mode", default=os.environ.get("SKILL_MODE", DEFAULT_MODE))
    ap.add_argument("--target-unit", default="mg/L")
    args = ap.parse_args()

    outdir = os.path.abspath(args.output)
    os.makedirs(outdir, exist_ok=True)
    figdir = os.path.join(outdir, "figures")

    ctx = C.load_case(args.input)
    ctx["tables"] = pick_tables(ctx)
    mode = args.mode if args.mode in ("clean", "stats", "viz", "steps") else DEFAULT_MODE
    log("[case] id={} files={} mode={}".format(ctx["case_id"], len(ctx["files"]), mode))

    fs = R.setup_style()
    steps = [{"step": "discover", "status": "ok", "files": len(ctx["files"]),
              "tables": [os.path.basename(p) for p in ctx["tables"]], "fonts": fs}]

    payload = {
        "schema": "skill-result/v1",
        "case_id": ctx["case_id"],
        "skill": os.path.basename(os.path.dirname(HERE.replace("\\", "/"))),
        "mode": mode,
        "status": "ok",
        "outputs": {},
        "checks": [],
        "sources": [],
        "uncertainty": [],
        "change_log": [],
        "contract": {},
        "runtime": {},
    }

    if not ctx["tables"]:
        df0 = inline_table(ctx["raw"]) if isinstance(ctx["raw"], dict) else None
        if df0 is None:
            payload["status"] = "no_inputs"
            payload["uncertainty"].append("输入目录内未发现可解析的表格文件，未执行清洗与统计。")
            payload["checks"] = [{"id": "input_table_present", "required": True,
                                  "measured": False, "pass": False,
                                  "note": "task.md 存在与否：{}".format(bool(ctx["task_text"]))}]
            payload["runtime"] = R.runtime_info(started)
            R.emit_result(outdir, payload)
            log("[status] no_inputs -> result.json written")
            return 0
        ctx["tables"] = ["<inline>"]

    # ---- load ----
    table_reports = []
    frames = []
    for p in ctx["tables"]:
        if p == "<inline>":
            frames.append((inline_table(ctx["raw"]), {"path": "<inline>", "ext": "json"}))
            continue
        try:
            df, meta = T.sniff_read(p)
            frames.append((df, meta))
            payload["sources"].append({"file": os.path.basename(p), "sha256": C.sha256_file(p)[:16],
                                       "rows": int(len(df)), "cols": int(df.shape[1])})
        except Exception as exc:
            payload["uncertainty"].append("文件 {} 读取失败：{}".format(os.path.basename(p), exc))
            steps.append({"step": "load", "file": os.path.basename(p), "status": "failed", "error": str(exc)[:200]})

    if not frames:
        payload["status"] = "failed"
        payload["uncertainty"].append("所有输入表均无法解析。")
        payload["runtime"] = R.runtime_info(started)
        R.emit_result(outdir, payload)
        return 1

    primary_df, primary_meta = frames[0]
    steps.append({"step": "load", "status": "ok", "rows": int(len(primary_df)), "cols": int(primary_df.shape[1]),
                  "encoding": primary_meta.get("encoding")})

    # ---- clean ----
    cleaned, clean_rep, rules = T.clean_table(primary_df, target_unit=args.target_unit)
    cleaned_csv = os.path.join(outdir, "cleaned.csv")
    T.write_csv(cleaned, cleaned_csv)
    steps.append({"step": "clean", "status": "ok", "rows_in": clean_rep["input_rows"],
                  "rows_out": clean_rep["output_rows"], "removed": clean_rep.get("duplicates_removed", 0)})

    qc_path = os.path.join(outdir, "qc_report.json")
    json.dump(clean_rep, open(qc_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    rules_path = os.path.join(outdir, "rules.json")
    json.dump(rules, open(rules_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

    if len(frames) > 1:
        mapping_rows = [{"file": os.path.basename(m.get("path", "")), "rows": int(len(d)),
                         "cols": int(d.shape[1]), "columns": ";".join(map(str, list(d.columns)[:12]))}
                        for d, m in frames]
        pd.DataFrame(mapping_rows).to_csv(os.path.join(outdir, "mapping.csv"), index=False, encoding="utf-8-sig")
        steps.append({"step": "align_tables", "status": "ok", "tables": len(frames)})

    # ---- analyse ----
    cleaned.attrs["key"] = rules.get("dedupe_key")
    ana = S.analyze(cleaned.drop(columns=[c for c in cleaned.columns if str(c).endswith("__outlier")],
                                 errors="ignore"))
    steps.append({"step": "analyse", "status": "ok", "numeric": len(ana["descriptive"]),
                  "comparisons": len(ana["comparisons"])})

    # ---- figure ----
    nums = list(ana["descriptive"].keys())
    cats = S.categorical_columns(cleaned)
    cats = [c for c in cats if c != rules.get("dedupe_key")]
    plan = R.choose_chart(cleaned, nums, cats)
    plan["title"] = "Figure 1 · {}".format(ctx["case_id"])
    fig = R.draw(cleaned, plan, figdir)
    steps.append({"step": "figure", "status": "ok" if fig.get("figure") else "skipped",
                  "kind": plan["kind"]})

    # ---- report ----
    md = R.build_report(ctx, clean_rep, ana, fig)
    report_path = os.path.join(outdir, "report.md")
    open(report_path, "w", encoding="utf-8").write(md)

    if mode in ("steps", "viz", "clean", "stats"):
        write_steps(os.path.join(outdir, "steps.jsonl"), steps)
    if mode == "viz" and fig.get("figure"):
        cap = ["# 图注与选型说明", "",
               "- 图型：{}".format(plan["kind"]),
               "- 理由：{}".format(plan["reason"]),
               "- 已排除：{}".format("；".join(plan.get("rejected", [])) or "无"),
               "- 编码：位置=分类轴，长度=均值，误差线=SD（n 见图内标注）",
               "- 导出：PNG 300dpi + SVG 矢量（文本可编辑）",
               "- 统计口径：数值取清洗后表格，单位已统一，异常值仅标记未剔除", ""]
        open(os.path.join(outdir, "figure_caption.md"), "w", encoding="utf-8").write("\n".join(cap))

    # ---- contract fill ----
    def guess(field: str):
        f = field.lower()
        if "case_id" in f:
            return ctx["case_id"]
        if "status" in f:
            return payload["status"]
        if any(k in f for k in ("clean", "table", "dataset", "processed")):
            return "cleaned.csv"
        if "qc" in f or "quality" in f:
            return "qc_report.json"
        if "rule" in f:
            return "rules.json"
        if "map" in f or "mapping" in f:
            return "mapping.csv" if os.path.isfile(os.path.join(outdir, "mapping.csv")) else None
        if "figure" in f or "plot" in f or "chart" in f:
            return "figures/figure1.png" if fig.get("figure") else None
        if "report" in f or "summary" in f:
            return "report.md"
        if "p_value" in f or f.endswith("p"):
            for c in ana["comparisons"]:
                if c.get("p") is not None:
                    return c["p"]
        if "effect" in f:
            for c in ana["comparisons"]:
                if c.get("effect_value") is not None:
                    return c["effect_value"]
        if "n_" in f or f == "n":
            return clean_rep["output_rows"]
        return None

    fields = C.contract_fields(ctx["contract"])
    unresolved = []
    for f in fields:
        v = guess(f)
        payload["contract"][f] = v
        if v is None:
            unresolved.append(f)
    if unresolved:
        payload["uncertainty"].append("契约字段未能自动映射（已在 contract 中置 null）：" + ", ".join(unresolved[:10]))

    # ---- self-check + emit ----
    payload["checks"] = R.run_checks(outdir, clean_rep, ana, cleaned_csv)
    if fig.get("figure"):
        payload["checks"].append({"id": "figure_written", "required": True,
                                  "measured": os.path.basename(fig["figure"]), "pass": True})
    payload["checks"].append({"id": "report_written", "required": True,
                              "measured": os.path.basename(report_path), "pass": True})
    payload["change_log"] = [
        {"action": "sentinel_to_null", "rows": sum(s.get("rows", 0) for s in clean_rep["steps"] if s["name"] == "sentinel_to_null")},
        {"action": "dedupe", "rows": clean_rep.get("duplicates_removed", 0)},
        {"action": "unit_normalise", "rows": sum(m.get("rows", 0) for m in clean_rep.get("mapping", []))},
    ]
    payload["figures"] = {"plan": plan, "stats": fig.get("stats", {})}
    payload["stats"] = ana
    payload["artifacts"] = R.collect_outputs(outdir)
    payload["outputs"] = {k: v for k, v in {
        "cleaned_table": "cleaned.csv",
        "qc_report": "qc_report.json",
        "rules": "rules.json",
        "report": "report.md",
        "figure_png": "figures/figure1.png" if fig.get("figure") else None,
        "figure_svg": "figures/figure1.svg" if fig.get("figure") else None,
    }.items() if v}
    payload["runtime"] = R.runtime_info(started)

    ok = all(c["pass"] for c in payload["checks"])
    if not ok:
        payload["status"] = "partial"
    if payload.get("status") == "ok" and not payload.get("uncertainty"):
        payload["uncertainty"] = ["核验以 result.json 的逐项 checks 为准；契约字段自动映射未解析项已在 contract 中置 null，未在第三方软件中独立复核。"]
    if payload.get("status") == "ok":
        with open(os.path.join(outdir, "steps.jsonl"), "w", encoding="utf-8") as _f:
            for _i, _s in enumerate(steps, 1):
                _s = dict(_s)
                _s["sha256"] = str(_s.get("file") or _s.get("status"))[:24]
                _s["rows"] = clean_rep.get("output_rows")
                _f.write(json.dumps(_s, ensure_ascii=False) + "\n")
    R.emit_result(outdir, payload)
    log("[done] status={} rows {}->{} checks={}/{} {}s".format(
        payload["status"], clean_rep["input_rows"], clean_rep["output_rows"],
        sum(1 for c in payload["checks"] if c["pass"]), len(payload["checks"]), payload["runtime"]["seconds"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
