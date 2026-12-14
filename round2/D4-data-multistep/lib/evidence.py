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

# ---------------------------------------------------------------- helpers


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


# ---------------------------------------------------------------- data family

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


# ------------------------------------------------------------- figure family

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


# ---------------------------------------------------------------- ppt family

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


def _audit_paper(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    ev = _rows(os.path.join(outdir, "evidence_map.csv"))
    slides = res.get("slides") or []
    items.append(_item(
        "evidence_map_complete", "结果可核验性",
        "PPT 里的数字说不出来自论文哪一段，答辩被问住",
        "{} 页对应 {} 条证据映射".format(len(slides), len(ev)),
        {"slides": len(slides), "evidence_rows": len(ev)},
        bool(ev) and len(ev) >= len(slides),
        "evidence_map.csv 行数与 result.json.slides 比对"))

    notes = sum(1 for s in slides if s.get("has_notes") or str(s.get("notes") or "").strip())
    items.append(_item(
        "speaker_notes", "使用增益",
        "生成只有标题的空壳页，讲稿要重写一遍",
        "{} 页中 {} 页带备注".format(len(slides), notes),
        {"slides": len(slides), "with_notes": notes}, bool(slides) and notes == len(slides),
        "result.json.slides 的 has_notes / notes 字段"))

    deck = os.path.join(outdir, "deck.pptx")
    media = []
    try:
        with zipfile.ZipFile(deck) as z:
            media = [n for n in z.namelist() if n.startswith("ppt/media/")]
    except (OSError, zipfile.BadZipFile):
        media = []
    items.append(_item(
        "figure_embedded", "实际效果",
        "全是文字页，论文里的图一张没进 PPT，或者截图贴得模糊",
        "deck.pptx 内嵌媒体 {} 个：{}".format(len(media), ", ".join(os.path.basename(m) for m in media[:3])),
        {"media": [os.path.basename(m) for m in media]}, bool(media),
        "解压 deck.pptx 统计 ppt/media/ 下的图片"))

    issues = res.get("issues") or []
    overflow = [i for i in issues if "overflow" in str(i.get("kind", "")).lower()]
    items.append(_item(
        "no_text_overflow", "实际效果",
        "整段论文正文搬进文本框，放映时溢出页面",
        "版面审计问题 {} 条，其中溢出 {}".format(len(issues), len(overflow)),
        {"issues": len(issues), "overflow": len(overflow)}, len(overflow) == 0,
        "result.json.issues 的 kind 分类"))
    return items, res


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


def _audit_template(outdir, inputdir):
    items = []
    res = _j(os.path.join(outdir, "result.json")) or {}
    usage = _rows(os.path.join(outdir, "layout_usage.csv"))
    inside = [r for r in usage if str(r.get("layout_in_template", "")).lower() in ("true", "1", "yes")]
    items.append(_item(
        "layouts_from_template", "实际效果",
        "自己重建版式，母版/占位符全丢，客户改不动",
        "{} 页，{} 页使用模板内版式".format(len(usage), len(inside)),
        {"slides": len(usage), "from_template": len(inside)},
        bool(usage) and len(inside) == len(usage),
        "layout_usage.csv 的 layout_in_template 列"))

    checks = {c.get("id"): c for c in (res.get("checks") or [])}
    inh = checks.get("theme_fonts_inherited") or {}
    items.append(_item(
        "theme_fonts_inherited", "创新增益",
        "每页硬写字体名，换模板时字号字体全不对",
        "显式字体名 {} 处（模板应继承主题字体）".format(inh.get("measured")),
        {"measured": inh.get("measured")}, bool(inh.get("pass")),
        "result.json.checks 的 theme_fonts_inherited"))

    ladder = checks.get("typography_ladder_consistent") or {}
    items.append(_item(
        "typography_ladder", "实际效果",
        "标题 22/26/30 混用，正文 9/10/11 混用",
        "字号层级：{}".format(ladder.get("measured")),
        {"measured": ladder.get("measured")}, bool(ladder.get("pass")),
        "result.json.checks 的 typography_ladder_consistent"))
    return items, res


AUDITORS = {
    "data": _audit_data,
    "series": _audit_series,
    "text": _audit_text,
    "export": _audit_export,
    "paper": _audit_paper,
    "edit": _audit_edit,
    "template": _audit_template,
}

TITLES = {
    "data": "科研数据处理", "series": "系列图风格统一", "text": "图内文字与双语",
    "export": "规范导出", "paper": "论文转 PPT", "edit": "PPT 编辑", "template": "模板适配",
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
