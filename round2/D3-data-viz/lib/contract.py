"""Contract discovery: read the case contract without assuming a fixed schema.

The platform hands us /input/case.json plus task.md. Field names vary across
cases, so nothing here is hard-coded to one challenge; instead we look for the
usual keys and keep the raw contract for the emitter.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

TEXT_EXT = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".csv", ".tsv",
            ".tex", ".py", ".sh", ".js", ".html", ".css", ".svg"}
TABLE_EXT = {".csv", ".tsv", ".xlsx", ".xls", ".json", ".parquet"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".pdf", ".eps", ".svg"}

CASE_KEYS = ("case_id", "caseId", "id", "case")
CONTRACT_KEYS = ("output_contract", "outputContract", "contract", "outputs_schema",
                 "result_schema", "required_outputs")


def sha256_file(path: str, limit: int = 0) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 16)
            if not chunk:
                break
            h.update(chunk)
            if limit and f.tell() > limit:
                break
    return h.hexdigest()


def find_file(root: str, names) -> str:
    for base, _dirs, files in os.walk(root):
        for fn in files:
            if fn in names:
                return os.path.join(base, fn)
    return ""


def load_case(input_dir: str) -> dict:
    """Return a dict with case_id, contract, task_text, files."""
    case_path = ""
    for cand in ("case.json", os.path.join("input", "case.json")):
        p = os.path.join(input_dir, cand)
        if os.path.isfile(p):
            case_path = p
            break
    if not case_path:
        case_path = find_file(input_dir, {"case.json"})

    raw = {}
    if case_path:
        try:
            raw = json.load(open(case_path, encoding="utf-8"))
        except Exception:
            try:
                raw = json.load(open(case_path, encoding="utf-8-sig"))
            except Exception:
                raw = {}

    task_path = find_file(input_dir, {"task.md", "TASK.md", "task.txt"})
    task_text = ""
    if task_path:
        task_text = open(task_path, encoding="utf-8", errors="replace").read()

    case_id = ""
    for k in CASE_KEYS:
        v = raw.get(k) if isinstance(raw, dict) else None
        if isinstance(v, (str, int)) and str(v).strip():
            case_id = str(v).strip()
            break
    if not case_id:
        m = re.search(r"case[_-]?id\s*[:=]\s*([A-Za-z0-9._-]+)", task_text, re.I)
        case_id = m.group(1) if m else (os.path.basename(input_dir.rstrip("/\\")) or "case")

    contract = {}
    for k in CONTRACT_KEYS:
        if isinstance(raw, dict) and isinstance(raw.get(k), (dict, list)):
            contract = raw[k]
            break

    files = []
    for base, _dirs, fns in os.walk(input_dir):
        for fn in fns:
            files.append(os.path.join(base, fn))
    files.sort()

    return {
        "case_id": case_id,
        "raw": raw,
        "contract": contract,
        "task_text": task_text,
        "input_dir": os.path.abspath(input_dir),
        "files": files,
        "task_path": task_path,
    }


def contract_fields(contract) -> list:
    """Flatten an output contract into a list of dotted field names."""
    out = []

    def walk(node, prefix=""):
        if isinstance(node, dict):
            props = node.get("properties") if isinstance(node.get("properties"), dict) else None
            if props:
                for k, v in props.items():
                    walk(v, (prefix + "." + k) if prefix else k)
                return
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    walk(v, (prefix + "." + k) if prefix else k)
                else:
                    out.append((prefix + "." + k) if prefix else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str):
                    out.append(v)
                else:
                    walk(v, prefix)

    if contract:
        walk(contract)
    seen, uniq = set(), []
    for f in out:
        if f and f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq


def detect_units(text: str) -> dict:
    """Pull unit hints out of free text (task.md or data dictionary)."""
    hints = {}
    for pat, unit in (
        (r"(mg\s*/\s*[lL])", "mg/L"),
        (r"(µg\s*/\s*m[lL]|ug\s*/\s*m[lL]|μg\s*/\s*m[lL])", "ug/mL"),
        (r"(ng\s*/\s*m[lL])", "ng/mL"),
        (r"(g\s*/\s*[lL])", "g/L"),
        (r"(mmol\s*/\s*[lL])", "mmol/L"),
        (r"(µmol\s*/\s*[lL]|umol\s*/\s*[lL])", "umol/L"),
        (r"(kpa|kpa\b)", "kPa"),
        (r"(°c|℃)", "degC"),
        (r"(\bmm\b)", "mm"),
        (r"(\bcm\b)", "cm"),
        (r"(\bml\b)", "mL"),
        (r"(\bul\b|µl|μl)", "uL"),
    ):
        if re.search(pat, text, re.I):
            hints.setdefault(unit, pat)
    return hints
