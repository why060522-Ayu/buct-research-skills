#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""交付前自检：契约字段、产物存在性、可疑空值。stdlib only。

用法:
  python verify.py --case /input/case.json --result /app/output/result.json \
      [--artifact outputs/x.docx] [--contract-key output_contract]
退出码 0=通过（可能有 warning），1=有 error。
"""
import argparse
import json
import os
import sys

PLACEHOLDERS = {"", "todo", "tbd", "n/a", "na", "xxx", "待补", "待定", "示例", "..."}


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def contract_fields(case, key="output_contract"):
    obj = case.get(key) or {}
    if isinstance(obj, dict):
        fields = obj.get("fields")
        if isinstance(fields, dict):
            return list(fields.keys())
        if isinstance(fields, list):
            return [f if isinstance(f, str) else f.get("name") for f in fields]
        return [k for k in obj.keys() if k not in ("notes", "description", "notes_zh")]
    if isinstance(obj, list):
        return [f if isinstance(f, str) else f.get("name") for f in obj]
    return []


def walk_empty(node, path="$", out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        for k, v in node.items():
            walk_empty(v, "%s.%s" % (path, k), out)
    elif isinstance(node, list):
        if not node:
            out.append((path, "empty list"))
        for i, v in enumerate(node):
            walk_empty(v, "%s[%d]" % (path, i), out)
    elif isinstance(node, str):
        if node.strip().lower() in PLACEHOLDERS:
            out.append((path, "placeholder/empty string"))
    elif node is None:
        out.append((path, "null"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case")
    ap.add_argument("--result", required=True)
    ap.add_argument("--artifact", action="append", default=[])
    ap.add_argument("--contract-key", default="output_contract")
    ap.add_argument("--strict", action="store_true", help="把 warning 当 error")
    args = ap.parse_args()

    errors, warnings = [], []
    try:
        result = load_json(args.result)
    except Exception as exc:
        print("ERROR result.json 无法解析: %s" % exc)
        return 1
    if not isinstance(result, dict):
        print("ERROR result.json 顶层必须是对象")
        return 1

    if not str(result.get("case_id", "")).strip():
        errors.append("缺 case_id（须原样回填契约里的 case_id）")
    if str(result.get("status", "")).lower() not in ("success", "partial", "blocked", "failed"):
        errors.append("status 缺失或不在 success|partial|blocked|failed 内")

    if args.case and os.path.exists(args.case):
        try:
            case = load_json(args.case)
            missing = [f for f in contract_fields(case, args.contract_key) if f not in result]
            if missing:
                errors.append("result.json 缺契约字段: %s" % ", ".join(missing))
            cid = case.get("case_id")
            if cid and str(result.get("case_id")) != str(cid):
                warnings.append("case_id 与 case.json 不一致: %r vs %r" % (result.get("case_id"), cid))
        except Exception as exc:
            warnings.append("case.json 读取失败: %s" % exc)
    else:
        warnings.append("未提供 --case，跳过契约字段核对")

    for p in args.artifact:
        full = p if os.path.isabs(p) else os.path.join("/app/output", p)
        if not os.path.exists(full):
            errors.append("声明的产物不存在: %s" % full)
        elif os.path.getsize(full) == 0:
            errors.append("声明的产物是空文件: %s" % full)

    for path, why in walk_empty(result):
        if path in ("$.case_id", "$.status"):
            continue
        warnings.append("%s -> %s" % (path, why))

    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)
    ok = not errors and (not args.strict or not warnings)
    print("RESULT %s (errors=%d, warnings=%d)" % ("PASS" if ok else "FAIL", len(errors), len(warnings)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
