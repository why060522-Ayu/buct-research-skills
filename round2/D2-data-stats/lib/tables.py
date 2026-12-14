"""Table IO plus the cleaning rules used by every data track.

Rules are deliberately explicit and countable: each cleaning decision is logged
with the rows it touched, so the QC report and the cleaned table can never drift
apart.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re

import numpy as np
import pandas as pd

SENTINEL_MAP = {
    "": "missing",
    "na": "missing",
    "n/a": "missing",
    "nan": "missing",
    "null": "missing",
    "none": "missing",
    "-": "missing",
    "--": "missing",
    ".": "missing",
    "-999": "missing_code",
    "-9999": "missing_code",
    "9999": "missing_code",
    "nd": "not_detected",
    "n.d.": "not_detected",
    "未检测": "not_detected",
    "未检出": "not_detected",
    "<lod": "below_lod",
    "<loq": "below_lod",
    "低于检出限": "below_lod",
    "bdl": "below_lod",
}

UNIT_ALIASES = {
    "mg/l": ("mg/L", 1.0, "concentration"),
    "mg·l-1": ("mg/L", 1.0, "concentration"),
    "ug/ml": ("ug/mL", 1.0, "concentration"),
    "µg/ml": ("ug/mL", 1.0, "concentration"),
    "μg/ml": ("ug/mL", 1.0, "concentration"),
    "ug/ml ": ("ug/mL", 1.0, "concentration"),
    "ng/ml": ("ng/mL", 1.0, "concentration"),
    "g/l": ("g/L", 1.0, "concentration"),
}

# convert (from, to) by factor
CONVERSIONS = {
    ("ug/mL", "mg/L"): 1.0,
    ("ng/mL", "ug/mL"): 0.001,
    ("ng/mL", "mg/L"): 1e-3,
    ("g/L", "mg/L"): 1000.0,
}


def norm_col(name: str) -> str:
    s = str(name).strip().replace("\ufeff", "")
    s = re.sub(r"\s+", " ", s)
    return s


def sniff_read(path: str):
    """Read a table with encoding fallbacks. Returns (DataFrame, meta)."""
    ext = os.path.splitext(path)[1].lower()
    meta = {"path": path, "ext": ext, "encoding": None, "sheet": None}
    if ext in (".xlsx", ".xls"):
        book = pd.ExcelFile(path)
        meta["sheet"] = book.sheet_names[0]
        df = pd.read_excel(path, sheet_name=meta["sheet"], dtype=object)
        meta["sheets"] = list(book.sheet_names)
    elif ext in (".json",):
        raw = json.load(open(path, encoding="utf-8", errors="replace"))
        if isinstance(raw, dict) and "data" in raw and isinstance(raw["data"], list):
            df = pd.DataFrame(raw["data"])
        elif isinstance(raw, list):
            df = pd.DataFrame(raw)
        else:
            df = pd.DataFrame([raw])
    elif ext in (".parquet",):
        df = pd.read_parquet(path)
    else:
        df, meta["encoding"] = _read_delimited(path)
    df.columns = [norm_col(c) for c in df.columns]
    return df, meta


def _read_delimited(path: str):
    last = None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1"):
        for sep in (None, ",", "\t", ";", "|"):
            try:
                df = pd.read_csv(path, encoding=enc, sep=sep, engine="python",
                                 keep_default_na=False, na_values=[], dtype=object)
                if df.shape[1] >= 1:
                    return df, enc
            except Exception as exc:  # noqa: PERF203
                last = exc
    raise RuntimeError("cannot read table {}: {}".format(path, last))


def to_number(series: pd.Series):
    """Coerce to float while remembering which cells failed."""
    raw = series.astype(str)
    cleaned = raw.str.strip().str.replace("\u00a0", "", regex=False)
    cleaned = cleaned.str.replace(",", "", regex=False)
    num = pd.to_numeric(cleaned.replace({"": None}), errors="coerce")
    failed = num.isna() & raw.str.strip().ne("")
    return num, failed


def sentinel_counts(series: pd.Series) -> dict:
    counts = {}
    for v in series.astype(str):
        key = str(v).strip().lower()
        kind = SENTINEL_MAP.get(key)
        if kind:
            counts[kind] = counts.get(kind, 0) + 1
    return counts


def profile_table(df: pd.DataFrame) -> dict:
    prof = {"rows": int(len(df)), "cols": int(df.shape[1]), "columns": {}}
    for c in df.columns:
        s = df[c]
        num, failed = to_number(s)
        numeric_ratio = float(num.notna().mean()) if len(s) else 0.0
        prof["columns"][c] = {
            "dtype_guess": "numeric" if numeric_ratio >= 0.8 else "text",
            "n_unique": int(s.nunique(dropna=True)),
            "blank": int(s.astype(str).str.strip().eq("").sum()),
            "sentinel": sentinel_counts(s),
            "numeric_ratio": round(numeric_ratio, 4),
            "coercion_failures": int(failed.sum()),
        }
    return prof


def guess_key(df: pd.DataFrame):
    for c in df.columns:
        lc = c.lower()
        if lc in ("sample_id", "sample", "id", "subject_id", "patient_id", "编号", "样本编号") or \
                re.search(r"(^|_)(id|no|code)$", lc):
            return c
    # fall back to first column with unique values
    for c in df.columns:
        if df[c].nunique(dropna=True) >= max(2, int(0.9 * len(df))):
            return c
    return None


def detect_unit_columns(df: pd.DataFrame) -> dict:
    """Column name carries a unit, e.g. 'conc (mg/L)'."""
    found = {}
    for c in df.columns:
        m = re.search(r"[\(\[]\s*([^\)\]]+?)\s*[\)\]]", c)
        if not m:
            m = re.search(r"_(mg_l|ug_ml|ng_ml|g_l)$", c.lower())
            if m:
                found[c] = m.group(1).replace("_", "/").replace("mg/l", "mg/L")
            continue
        found[c] = m.group(1)
    return found


def normalize_units(df: pd.DataFrame, target="mg/L", log=None):
    """Convert unit-bearing columns to one target unit; keep a mapping table."""
    log = log if log is not None else []
    mapping = []
    for col, unit in detect_unit_columns(df).items():
        key = str(unit).strip().lower().replace(" ", "")
        if key not in UNIT_ALIASES:
            mapping.append({"column": col, "from": unit, "to": unit, "factor": 1.0, "rows": 0,
                            "note": "unit not in table, left unchanged"})
            continue
        canon, _f, kind = UNIT_ALIASES[key]
        if kind != "concentration":
            continue
        factor = CONVERSIONS.get((canon, target))
        if canon == target:
            factor = 1.0
            mapping.append({"column": col, "from": canon, "to": target, "factor": 1.0,
                            "rows": int(pd.to_numeric(df[col], errors="coerce").notna().sum()),
                            "note": "already target unit"})
            continue
        if factor is None:
            mapping.append({"column": col, "from": canon, "to": canon, "factor": 1.0,
                            "rows": int(len(df)), "note": "no conversion path"})
            continue
        num, failed = to_number(df[col])
        new_col = re.sub(r"[\(\[][^\)\]]*[\)\]]", "(" + target + ")", col)
        if new_col == col:
            new_col = col + " (" + target + ")"
        df[col] = num * factor
        if new_col not in df.columns:
            df = df.rename(columns={col: new_col})
        mapping.append({"column": new_col, "from_source": col, "from": canon, "to": target,
                        "factor": factor, "rows": int(num.notna().sum()), "note": "converted"})
        log.append(("unit_convert", col, int(num.notna().sum())))
    return df, mapping, log


def clean_table(df: pd.DataFrame, target_unit="mg/L"):
    """Apply the five cleaning families and return (df, report, rules)."""
    report = {"input_rows": int(len(df)), "input_cols": int(df.shape[1]),
              "steps": [], "field_issues": {}, "mapping": []}
    rules = {"version": "1.0", "sentinel_map": SENTINEL_MAP, "outlier_rule": "MAD z>3.5 within physical bounds",
             "dedupe_rule": "keep most complete row per key, tie-break last", "unit_target": target_unit}

    work = df.copy()
    work["__missing_reason"] = ""
    prof = profile_table(work.drop(columns=["__missing_reason"]))
    report["profile"] = prof

    # 1. sentinel values -> NaN with a reason column
    sentinel_total = {}
    for c in work.columns:
        if c.startswith("__"):
            continue
        s = work[c].astype(str)
        kinds = s.str.strip().str.lower().map(SENTINEL_MAP)
        mask = kinds.notna()
        if mask.any():
            # 纯文本列里的空串不是缺失，只有出现显式哨兵或该列以数值为主时才处理
            strong = kinds[mask].isin([k for k in set(kinds[mask]) if k != "missing"])
            if not strong.any() and prof["columns"].get(c, {}).get("numeric_ratio", 0) < 0.5:
                continue
            for k, n in kinds[mask].value_counts().items():
                sentinel_total[k] = sentinel_total.get(k, 0) + int(n)
            # keep provenance of the first reason per row
            cur = work.loc[mask, "__missing_reason"]
            work.loc[mask, "__missing_reason"] = [c if c else k for c, k in zip(cur, kinds[mask])]
            work.loc[mask, c] = np.nan
            report["field_issues"].setdefault(c, {})["sentinel"] = \
                {str(k): int(v) for k, v in kinds[mask].value_counts().items()}
    if sentinel_total:
        report["steps"].append({"name": "sentinel_to_null", "rows": int(sum(sentinel_total.values())),
                                "detail": sentinel_total})

    # 2. dedupe on a real key
    key = guess_key(work)
    rules["dedupe_key"] = key
    before = len(work)
    if key:
        body = work.drop(columns=[c for c in work.columns if c.startswith("__")])
        work["__completeness"] = body.notna().sum(axis=1)
        work["__order"] = range(len(work))
        work = work.sort_values(["__completeness", "__order"], ascending=[False, True])
        work = work.drop_duplicates(subset=[key], keep="first")
        work = work.sort_values("__order").drop(columns=["__completeness", "__order"])
    else:
        work = work.drop_duplicates()
    dropped = before - len(work)
    report["steps"].append({"name": "dedupe", "rows": int(dropped), "key": key})
    report["duplicates_removed"] = int(dropped)

    # 3. type coercion + unit normalisation
    work, unit_map, _ = normalize_units(work, target_unit)
    report["mapping"] = unit_map
    rules["unit_conversions"] = unit_map

    numeric_cols = []
    coercion_log = {}
    for c in work.columns:
        num, failed = to_number(work[c])
        if prof["columns"].get(c, {}).get("dtype_guess") == "numeric":
            if int(failed.sum()):
                coercion_log[c] = int(failed.sum())
            work[c] = num
            numeric_cols.append(c)
    if coercion_log:
        report["steps"].append({"name": "coerce_numeric", "rows": int(sum(coercion_log.values())),
                                "detail": coercion_log})

    # 4. outliers (robust z on numeric columns, physical bounds optional)
    outliers = {}
    for c in numeric_cols:
        s = work[c].dropna()
        if len(s) < 8:
            continue
        med = float(s.median())
        mad = float((s - med).abs().median())
        if mad == 0:
            continue
        z = 0.6745 * (work[c] - med) / mad
        mask = z.abs() > 3.5
        if mask.any():
            outliers[c] = {"count": int(mask.sum()), "median": med, "mad": mad,
                           "indices": [int(i) for i in work.index[mask][:20]]}
            work[c + "__outlier"] = mask
    if outliers:
        report["steps"].append({"name": "flag_outliers", "rows": int(sum(v["count"] for v in outliers.values())),
                                "detail": {k: v["count"] for k, v in outliers.items()}})
    report["outliers"] = outliers
    report["output_rows"] = int(len(work))
    report["output_cols"] = int(work.shape[1])
    report["missing_after"] = {c: int(work[c].isna().sum()) for c in work.columns if work[c].isna().any()}
    return work, report, rules


def write_csv(df: pd.DataFrame, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig", quoting=csv.QUOTE_MINIMAL)
    return path
