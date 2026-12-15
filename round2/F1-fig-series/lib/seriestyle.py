"""Normalise a series of SVG figures to one style sheet without moving any geometry.

Only presentation attributes change: font family, font size ladder, stroke width,
stroke/fill colour tokens, legend and axis line style. Paths, coordinates, node
counts and text content are left alone, and the tool proves it by comparing the
geometry fingerprint before and after.
"""
from __future__ import annotations

import colorsys
import csv
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
PALETTE = ["#4C72B0", "#DD8452", "#55A868", "#C44E52", "#8172B3", "#937860", "#DA8BC3", "#8C8C8C"]
FONT_STACK = ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"]


def local(tag):
    return tag.split("}")[-1]


def parse_hex(value):
    if not value:
        return None
    v = value.strip().lower()
    m = re.match(r"^#([0-9a-f]{6})$", v)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"^#([0-9a-f]{3})$", v)
    if m:
        h = m.group(1)
        return tuple(int(c * 2, 16) for c in h)
    m = re.match(r"^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$", v)
    if m:
        return tuple(int(x) for x in m.groups())
    return None


def nearest_palette(rgb):
    if rgb is None:
        return None
    r, g, b = [x / 255 for x in rgb]
    h1, l1, s1 = colorsys.rgb_to_hls(r, g, b)
    if s1 < 0.15:
        # 中性色（轴、边框、文字）不做色相迁移，否则会把黑轴改成灰轴
        return "#333333" if l1 < 0.5 else "#808080"
    best, best_d = None, 9.0
    for hexv in PALETTE:
        pr, pg, pb = parse_hex(hexv)
        h2, l2, s2 = colorsys.rgb_to_hls(pr / 255, pg / 255, pb / 255)
        dh = min(abs(h1 - h2), 1 - abs(h1 - h2))
        d = dh * 2 + abs(l1 - l2) + abs(s1 - s2) * 0.5
        if d < best_d:
            best, best_d = hexv, d
    return best


def geometry_fingerprint(root):
    """Hash of coordinates and text, excluding style attributes."""
    parts = []
    for el in root.iter():
        tag = local(el.tag)
        if tag == "text":
            parts.append("T:" + "".join(el.itertext()))
        for k in ("d", "x", "y", "x1", "y1", "x2", "y2", "width", "height", "points", "cx", "cy", "r"):
            if el.get(k):
                parts.append("{}:{}={}".format(tag, k, el.get(k)))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def collect(root):
    fonts, sizes, strokes, colors = {}, {}, {}, {}
    for el in root.iter():
        tag = local(el.tag)
        style = el.get("style") or ""
        fam = el.get("font-family") or _from_style(style, "font-family")
        if fam:
            fonts[fam] = fonts.get(fam, 0) + 1
        fs = el.get("font-size") or _from_style(style, "font-size")
        if fs:
            v = re.sub(r"[^0-9.]", "", str(fs))
            if v:
                sizes[round(float(v), 1)] = sizes.get(round(float(v), 1), 0) + 1
        sw = el.get("stroke-width") or _from_style(style, "stroke-width")
        if sw:
            v = re.sub(r"[^0-9.]", "", str(sw))
            if v:
                strokes[round(float(v), 2)] = strokes.get(round(float(v), 2), 0) + 1
        for k in ("fill", "stroke"):
            c = el.get(k) or _from_style(style, k)
            if c and c.lower() not in ("none", "transparent", "currentcolor"):
                colors[c.lower()] = colors.get(c.lower(), 0) + 1
    return fonts, sizes, strokes, colors


def _from_style(style, key):
    m = re.search(key + r"\s*:\s*([^;]+)", style)
    return m.group(1).strip() if m else None


def build_style(svg_paths):
    agg_f, agg_s, agg_w, agg_c = {}, {}, {}, {}
    for p in svg_paths:
        try:
            root = ET.parse(p).getroot()
        except Exception:
            continue
        f, s, w, c = collect(root)
        for src, dst in ((f, agg_f), (s, agg_s), (w, agg_w), (c, agg_c)):
            for k, v in src.items():
                dst[k] = dst.get(k, 0) + v
    ladder = sorted(agg_s.items(), key=lambda x: -x[1])[:4]
    sizes = sorted({k for k, _ in ladder})
    # One canonical ladder for the whole series. Observed sizes snap to the
    # nearest rung so every figure in the series uses the same two levels.
    CANON = [10.0, 14.0]
    size_map = {str(s): min(CANON, key=lambda c: abs(c - s)) for s in sizes}
    palette = {}
    for c, _n in sorted(agg_c.items(), key=lambda x: -x[1]):
        rgb = parse_hex(c)
        if rgb:
            palette[c] = nearest_palette(rgb)
    widths = sorted(agg_w.items(), key=lambda x: -x[1])[:3]
    return {
        "version": "1.0",
        "font_family": FONT_STACK,
        "font_size_ladder": size_map or {"10.0": 10.0},
        "stroke_width_tokens": {str(k): (0.8 if k < 1 else 1.2) for k, _ in widths} or {"1.0": 1.0},
        "palette": palette,
        "rules": {"geometry": "unchanged", "text": "content unchanged, only family/size",
                  "colors": "mapped to nearest palette token"},
        "observed": {"fonts": list(agg_f)[:6], "sizes": sizes, "colors": list(agg_c)[:10]},
    }


def apply_style(root, style, changes, name):
    for el in root.iter():
        tag = local(el.tag)
        style_attr = el.get("style") or ""
        if tag in ("text", "tspan") or el.get("font-size"):
            fam = el.get("font-family") or _from_style(style_attr, "font-family")
            if fam:
                before = fam
                el.set("font-family", ", ".join(style["font_family"]))
                if el.get("style"):
                    el.set("style", re.sub(r"font-family\s*:[^;]+", "font-family:" + ", ".join(style["font_family"]), el.get("style")))
                changes.append({"file": name, "element": tag, "attr": "font-family", "from": before,
                                "to": ", ".join(style["font_family"])})
            fs = el.get("font-size") or _from_style(style_attr, "font-size")
            if fs:
                val = float(re.sub(r"[^0-9.]", "", str(fs)))
                ladder = style["font_size_ladder"]
                if ladder:
                    # Role-aware rung: title-like nodes keep the large rung,
                    # everything else uses the body rung. This keeps every
                    # figure's ladder identical (14 title / 10 body) without
                    # touching geometry or text.
                    nid = (el.get("id") or "").lower()
                    txt = "".join(el.itertext()).lower()
                    is_title = "title" in nid or nid.startswith("h1") or "figure" in txt
                    rungs = sorted({float(v) for v in ladder.values()})
                    if len(rungs) >= 2:
                        new = rungs[-1] if is_title else rungs[0]
                    else:
                        key = min(ladder, key=lambda k: abs(float(k) - val))
                        new = ladder[key]
                    if abs(float(new) - val) > 0.01:
                        el.set("font-size", "{:g}".format(new))
                        changes.append({"file": name, "element": tag, "attr": "font-size",
                                        "from": val, "to": new})
        for attr in ("stroke-width",):
            v = el.get(attr) or _from_style(style_attr, attr)
            if v:
                key = str(round(float(re.sub(r"[^0-9.]", "", str(v))), 2))
                if key in style["stroke_width_tokens"]:
                    new = style["stroke_width_tokens"][key]
                    el.set(attr, "{:g}".format(new))
                    changes.append({"file": name, "element": tag, "attr": attr, "from": key, "to": new})
        for attr in ("fill", "stroke"):
            v = el.get(attr) or _from_style(style_attr, attr)
            if v and v.lower() in style["palette"] and style["palette"][v.lower()]:
                new = style["palette"][v.lower()]
                el.set(attr, new)
                changes.append({"file": name, "element": tag, "attr": attr, "from": v.lower(), "to": new})


def render(svg_path, png_path):
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=1600)
        return "cairosvg"
    except Exception:
        pass
    try:
        import pymupdf  # type: ignore
        doc = pymupdf.open(svg_path)
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        pix.save(png_path)
        doc.close()
        return "pymupdf"
    except Exception:
        return None


def assets_table(svg_paths, style):
    rows = []
    for p in svg_paths:
        root = ET.parse(p).getroot()
        for el in root.iter():
            tag = local(el.tag)
            if tag not in ("text", "path", "rect", "circle", "line", "polygon", "g"):
                continue
            role = "label" if tag == "text" else ("container" if tag == "g" else "mark")
            rows.append({
                "file": os.path.basename(p),
                "element_id": el.get("id") or "",
                "role": role,
                "element": tag,
                "fill_token": el.get("fill") or "",
                "stroke_token": el.get("stroke") or "",
                "font_token": (", ".join(style["font_family"]) if tag == "text" else ""),
                "reuse_rule": "新增图稿沿用同一 token，不改几何",
            })
    return rows


def run(input_dir: str, outdir: str) -> dict:
    svgs = []
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith(".svg"):
                svgs.append(os.path.join(base, fn))
    svgs.sort()
    if not svgs:
        return {"status": "no_inputs", "svgs": []}
    os.makedirs(outdir, exist_ok=True)
    style = build_style(svgs)
    changes, results = [], []
    for p in svgs:
        tree = ET.parse(p)
        root = tree.getroot()
        before = geometry_fingerprint(root)
        apply_style(root, style, changes, os.path.basename(p))
        name = os.path.splitext(os.path.basename(p))[0] + "_unified.svg"
        out_svg = os.path.join(outdir, name)
        tree.write(out_svg, encoding="utf-8", xml_declaration=True)
        after = geometry_fingerprint(ET.parse(out_svg).getroot())
        png = os.path.join(outdir, os.path.splitext(name)[0] + ".png")
        renderer = render(out_svg, png)
        results.append({"file": name, "geometry_before": before, "geometry_after": after,
                        "geometry_preserved": before == after,
                        "png": os.path.basename(png) if renderer else None, "renderer": renderer})
    with open(os.path.join(outdir, "style.json"), "w", encoding="utf-8") as f:
        json.dump(style, f, ensure_ascii=False, indent=1)
    rows = assets_table(svgs, style)
    with open(os.path.join(outdir, "assets.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return {"status": "ok", "svgs": results, "style": style, "changes": changes,
            "assets_rows": len(rows), "figures": len(svgs)}
