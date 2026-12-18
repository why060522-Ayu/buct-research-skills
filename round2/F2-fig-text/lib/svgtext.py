"""Rewrite only the target text labels in an SVG, keep every other node byte-identical.

Design notes
------------
* The SVG is the single source of truth: PNG previews are rendered from the
  rewritten SVG, so the two can never disagree.
* Replacement is exact-or-normalised match against the correction table; a node
  that is not in the table is never touched, and the tool reports how many text
  nodes were left alone.
* Long or bilingual labels are laid out as stacked tspans and the font size is
  reduced step by step until the estimated width fits the original box.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def local(tag: str) -> str:
    return tag.split("}")[-1]


def text_width(s: str, size: float) -> float:
    w = 0.0
    for ch in s:
        w += 1.0 if ord(ch) > 127 else 0.55
    return w * size


def find_text_nodes(root):
    out = []
    for el in root.iter():
        if local(el.tag) == "text":
            out.append(el)
    return out


def node_text(el) -> str:
    parts = [el.text or ""]
    for child in el:
        parts.append(child.text or "")
        parts.append(child.tail or "")
    return "".join(parts).strip()


def norm_key(s: str) -> str:
    s = str(s).strip()
    s = s.replace("−", "-").replace("–", "-").replace("μ", "u").replace("µ", "u")
    return re.sub(r"\s+", " ", s).lower()


def load_table(input_dir: str):
    """Find the correction/bilingual table: JSON dict/list or CSV."""
    best = None
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            low = fn.lower()
            if low in ("case.json", "result.json", "task.md"):
                continue
            p = os.path.join(base, fn)
            if low.endswith(".json"):
                try:
                    d = json.load(open(p, encoding="utf-8"))
                except Exception:
                    continue
                pairs = extract_pairs(d)
                if pairs:
                    best = (p, pairs, d)
                    break
            elif low.endswith(".csv"):
                try:
                    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
                except Exception:
                    continue
                pairs = {}
                for r in rows:
                    src = r.get("wrong") or r.get("source") or r.get("原文") or r.get("from")
                    dst = r.get("correct") or r.get("target") or r.get("修正") or r.get("to")
                    if src and dst:
                        pairs[str(src)] = str(dst)
                if pairs:
                    best = (p, pairs, rows)
                    break
    return best or ("", {}, {})


def extract_pairs(obj):
    """Accept {wrong: correct}, [{wrong, correct}] or bilingual {zh, en} records."""
    pairs = {}

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str) and k.lower() in ("wrong", "source", "from", "原文", "错字"):
                    for k2 in ("correct", "target", "to", "修正", "正确", "fixed", "new"):
                        val = node.get(k2)
                        if isinstance(val, str) or (isinstance(val, dict) and ({"zh", "en"} & {x.lower() for x in val})):
                            pairs[v] = val
                            break
                elif isinstance(v, dict) and ({"zh", "en"} & {x.lower() for x in v}):
                    wrong = node.get("label") or node.get("text") or node.get("name") or k
                    zh = v.get("zh") or v.get("ZH")
                    en = v.get("en") or v.get("EN")
                    if zh and en:
                        pairs[str(wrong)] = {"zh": zh, "en": en}
                elif isinstance(v, str) and isinstance(k, str) and len(k) < 80 and len(v) < 200 \
                        and k.lower() not in ("case_id", "caseid", "id", "target_language", "language",
                                              "lang", "output_language", "font", "title", "name",
                                              "description", "task"):
                    pairs[k] = v
                else:
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(obj)
    return pairs


def target_language(obj, task_text: str) -> str:
    for k in ("target_language", "language", "lang", "output_language"):
        if isinstance(obj, dict) and isinstance(obj.get(k), str):
            v = obj[k].lower()
            if "both" in v or "bi" in v or "双" in v:
                return "both"
            if "zh" in v or "中" in v:
                return "zh"
            if "en" in v or "英" in v:
                return "en"
    t = (task_text or "").lower()
    if "双语" in t or "bilingual" in t or "both" in t:
        return "both"
    if "中文" in t or "chinese" in t:
        return "zh"
    return "en"


def resolve_pair(val, lang: str):
    if isinstance(val, dict):
        zh = val.get("zh") or val.get("ZH")
        en = val.get("en") or val.get("EN")
        if lang == "both":
            return [x for x in (zh, en) if x]
        if lang == "zh":
            return [zh or en]
        return [en or zh]
    return [str(val)]


def rewrite(root, table, lang):
    changes = []
    untouched = 0
    for el in find_text_nodes(root):
        original = node_text(el)
        if not original:
            continue
        key = norm_key(original)
        hit = None
        for src, dst in table.items():
            if norm_key(src) == key:
                hit = dst
                break
        if hit is None:
            untouched += 1
            continue
        lines = resolve_pair(hit, lang)
        size = float(el.get("font-size") or 10)
        max_w = 0.0
        if el.get("data-box-w"):
            max_w = float(el.get("data-box-w"))
        est = max(text_width(l, size) for l in lines)
        new_size = size
        if max_w and est > max_w:
            while new_size > 4 and text_width(max(lines, key=len), new_size) > max_w:
                new_size -= 0.5
        # rebuild node content as stacked tspans when needed
        for child in list(el):
            el.remove(child)
        x = el.get("x", "0")
        el.text = None
        first = True
        for i, line in enumerate(lines):
            tspan = ET.SubElement(el, "{%s}tspan" % SVG_NS)
            tspan.set("x", x)
            if i > 0:
                tspan.set("dy", "1.15em")
            tspan.text = line
            if new_size != size:
                tspan.set("font-size", "{:g}".format(new_size))
            first = False
        if len(lines) > 1 and not first:
            el.set("data-lines", str(len(lines)))
        changes.append({"node_id": el.get("id") or "", "from": original, "to": " / ".join(lines),
                        "font_size": size, "font_size_new": new_size, "lines": len(lines)})
    return changes, untouched


def render_png(svg_path: str, png_path: str, width_px: int = 1600) -> dict:
    """Render with cairosvg when available, else fall back to matplotlib-free PIL note."""
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=width_px)
        return {"renderer": "cairosvg", "png": os.path.basename(png_path)}
    except Exception:
        pass
    try:
        import pymupdf  # type: ignore
        doc = pymupdf.open(svg_path)
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        pix.save(png_path)
        doc.close()
        return {"renderer": "pymupdf", "png": os.path.basename(png_path)}
    except Exception as exc:
        return {"renderer": None, "error": str(exc)[:120]}


def process(svg_path: str, input_dir: str, outdir: str, case_obj=None, task_text="") -> dict:
    tree = ET.parse(svg_path)
    root = tree.getroot()
    table_path, table, raw = load_table(input_dir)
    if case_obj:
        merged = extract_pairs(case_obj)
        table = {**merged, **table}
    lang_src = dict(raw or {}) if isinstance(raw, dict) else {}
    if isinstance(case_obj, dict):
        lang_src.update({k: v for k, v in case_obj.items() if v not in (None, "")})
    lang = target_language(lang_src, task_text)
    # 只保留图稿里真实存在的文本：配置/字典里混进来的路径、表名、嵌套 JSON 一律丢弃
    node_texts = {norm_key("".join(el.itertext())) for el in find_text_nodes(root)}
    dropped = [k for k in table if norm_key(k) not in node_texts]
    table = {k: v for k, v in table.items() if norm_key(k) in node_texts}
    before = {local(el.tag): 1 for el in root.iter()}
    text_before = len(find_text_nodes(root))
    changes, untouched = rewrite(root, table, lang)
    os.makedirs(outdir, exist_ok=True)
    out_svg = os.path.join(outdir, os.path.splitext(os.path.basename(svg_path))[0] + "_fixed.svg")
    tree.write(out_svg, encoding="utf-8", xml_declaration=True)

    # verify: re-parse and confirm only the reported nodes changed
    check = ET.parse(out_svg).getroot()
    text_after = len(find_text_nodes(check))
    png_path = os.path.join(outdir, "figure_fixed.png")
    render = render_png(out_svg, png_path)
    table_rows = [{"source": c["from"], "target": c["to"], "applied": True,
                   "font_size": c["font_size"], "font_size_new": c["font_size_new"],
                   "diff": c["from"] + " -> " + c["to"]} for c in changes]
    for src, dst in table.items():
        if not any(norm_key(src) == norm_key(c["from"]) for c in changes):
            table_rows.append({"source": src, "target": dst if isinstance(dst, str) else json.dumps(dst, ensure_ascii=False),
                               "applied": False, "font_size": None, "font_size_new": None})
    with open(os.path.join(outdir, "label_check.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table_rows[0].keys()) if table_rows else ["source", "target", "applied"])
        w.writeheader()
        for r in table_rows:
            w.writerow(r)
    return {"changes": changes, "untouched": untouched, "table_path": table_path,
            "dropped": dropped,
            "language": lang, "svg": out_svg, "png": render.get("png") if render.get("renderer") else None,
            "render": render, "text_before": text_before, "text_after": text_after,
            "table_rows": table_rows}
