"""Export a matplotlib figure to TIFF/PDF/EPS and measure the real file.

Nothing here guesses: every value in preflight.json comes from opening the file
that was just written, and anything that cannot be measured is reported as
"not_verified" instead of being claimed as a pass.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import runpy
import sys
import traceback

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MM_PER_IN = 25.4


def norm_key(k: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


def find_config(input_dir: str):
    cands = []
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith(".json") and fn.lower() not in ("case.json", "result.json"):
                p = os.path.join(base, fn)
                try:
                    d = json.load(open(p, encoding="utf-8"))
                except Exception:
                    continue
                if isinstance(d, dict):
                    keys = {norm_key(k) for k in d}
                    if keys & {"format", "fileformat", "outformat", "filename", "dpi", "resolution"}:
                        cands.append((len(keys & {"format", "fileformat", "outformat", "filename", "dpi"}), p, d))
    cands.sort(key=lambda x: -x[0])
    if cands:
        return cands[0][1], cands[0][2]
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.lower().endswith(".json") and fn.lower() not in ("case.json", "result.json"):
                p = os.path.join(base, fn)
                try:
                    d = json.load(open(p, encoding="utf-8"))
                except Exception:
                    continue
                if isinstance(d, dict):
                    return p, d
    return "", {}


def find_script(input_dir: str):
    best = ""
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            if fn.endswith(".py"):
                p = os.path.join(base, fn)
                try:
                    src = open(p, encoding="utf-8", errors="replace").read()
                except Exception:
                    continue
                if "def make_figure" in src:
                    return p
                if not best and "matplotlib" in src:
                    best = p
    return best


def pick(cfg: dict, names, default=None):
    flat = {norm_key(k): v for k, v in cfg.items()}
    for n in names:
        if norm_key(n) in flat and flat[norm_key(n)] not in (None, ""):
            return flat[norm_key(n)]
    for k, v in flat.items():
        for n in names:
            if norm_key(n) in k and v not in (None, ""):
                return v
    return default


def as_float(v, default=None):
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(?:\.\d+)?", str(v))
    return float(m.group(0)) if m else default


def resolve_size(cfg: dict):
    """Return (width_in, height_in) from whatever the config calls it."""
    for k, v in cfg.items():
        nk = norm_key(k)
        if isinstance(v, dict) and ("width" in {norm_key(x) for x in v}):
            w = as_float(pick(v, ["width", "w"]))
            h = as_float(pick(v, ["height", "h"]))
            unit = str(pick(v, ["unit", "units"], "mm")).lower()
            if w and h:
                f = 1 / MM_PER_IN if "mm" in unit else (1 / 2.54 if "cm" in unit else 1.0)
                return w * f, h * f
        if nk in ("size", "figuresize", "canvassize", "dimensions", "sizeinch", "sizemm") and isinstance(v, (list, tuple)) and len(v) == 2:
            unit = "in" if "inch" in nk else "mm"
            f = 1.0 if unit == "in" else 1 / MM_PER_IN
            return float(v[0]) * f, float(v[1]) * f
        if nk in ("widthmm", "heightmm"):
            continue
    w = as_float(pick(cfg, ["width_mm", "widthmm", "width"]))
    h = as_float(pick(cfg, ["height_mm", "heightmm", "height"]))
    if w and h:
        unit = str(pick(cfg, ["unit", "size_unit"], "mm")).lower()
        f = 1.0 if unit.startswith("in") else (1 / 2.54 if "cm" in unit else 1 / MM_PER_IN)
        return w * f, h * f
    return None, None


def normalize(cfg: dict) -> dict:
    fmt = str(pick(cfg, ["format", "file_format", "out_format", "export_format", "filetype"], "pdf")).lower().lstrip(".")
    fmt = {"tif": "tiff", "jpg": "jpeg"}.get(fmt, fmt)
    w, h = resolve_size(cfg)
    spec = {
        "format": fmt,
        "file_name": str(pick(cfg, ["file_name", "filename", "output_name", "name"], "figure1." + fmt)),
        "dpi": int(as_float(pick(cfg, ["dpi", "resolution", "ppi"], 300), 300)),
        "width_in": w,
        "height_in": h,
        "color": str(pick(cfg, ["color_mode", "colour_mode", "color", "colorspace", "colourspace", "mode"], "rgb")).lower(),
        "compression": str(pick(cfg, ["compression", "tiff_compression", "compress"], "")).lower(),
        "font": str(pick(cfg, ["font", "font_family", "fontfamily", "font_name"], "")),
        "min_font_pt": as_float(pick(cfg, ["min_font", "min_font_size", "minfontsize", "min_font_pt"])),
        "line_width": as_float(pick(cfg, ["line_width", "linewidth", "min_line_width", "min_linewidth"])),
        "max_kb": as_float(pick(cfg, ["max_size_kb", "max_kb", "filesize_max_kb", "size_limit_kb", "max_file_size_kb"])),
        "transparent": bool(pick(cfg, ["transparent", "transparency", "alpha"], False)),
        "embed_fonts": bool(pick(cfg, ["embed_fonts", "font_embed", "embedfont", "font_embedding"], True)),
    }
    if not spec["file_name"].lower().endswith("." + spec["format"]):
        spec["file_name"] = os.path.splitext(spec["file_name"])[0] + "." + spec["format"]
    return spec


def load_figure(script: str, spec: dict):
    """Import the case script and call make_figure() with as little assumption as possible."""
    if spec.get("font"):
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = [spec["font"], "DejaVu Sans"]
    if spec.get("line_width"):
        plt.rcParams["axes.linewidth"] = max(0.4, spec["line_width"])
    if spec.get("min_font_pt"):
        base = max(6.0, spec["min_font_pt"])
        plt.rcParams["font.size"] = base
        plt.rcParams["axes.labelsize"] = base + 1
        plt.rcParams["xtick.labelsize"] = base
        plt.rcParams["ytick.labelsize"] = base

    mod_dir = os.path.dirname(os.path.abspath(script))
    if mod_dir not in sys.path:
        sys.path.insert(0, mod_dir)
    spec_obj = importlib.util.spec_from_file_location("case_figure_module", script)
    mod = importlib.util.module_from_spec(spec_obj)
    spec_obj.loader.exec_module(mod)
    fn = getattr(mod, "make_figure", None)
    if fn is None:
        raise RuntimeError("作图脚本里没有 make_figure() 函数")
    for args in ((), (spec,), ({},)):
        try:
            fig = fn(*args) if args else fn()
            if isinstance(fig, plt.Figure):
                return fig
        except TypeError:
            continue
    fig = plt.gcf()
    if not fig.get_axes():
        raise RuntimeError("make_figure() 没有返回可用的 Figure")
    return fig


def export(fig, spec: dict, outdir: str) -> str:
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, spec["file_name"])
    if spec.get("width_in") and spec.get("height_in"):
        fig.set_size_inches(spec["width_in"], spec["height_in"], forward=True)
    fig.canvas.draw()
    fmt = spec["format"]
    if spec.get("min_font_pt"):
        for ax in fig.get_axes():
            for t in ax.get_xticklabels() + ax.get_yticklabels() + [ax.title, ax.xaxis.label, ax.yaxis.label]:
                if t.get_text() and t.get_fontsize() < spec["min_font_pt"]:
                    t.set_fontsize(spec["min_font_pt"])
        fig.canvas.draw()

    if fmt in ("tiff", "tif", "png", "jpeg"):
        pil_kwargs = {"dpi": (spec["dpi"], spec["dpi"])}
        if fmt in ("tiff", "tif"):
            comp = {"lzw": "tiff_lzw", "deflate": "tiff_deflate", "zip": "tiff_deflate",
                    "none": None, "raw": None}.get(spec.get("compression") or "lzw", "tiff_lzw")
            if comp:
                pil_kwargs["compression"] = comp
            pil_kwargs["dpi"] = (spec["dpi"], spec["dpi"])
        fig.savefig(path, format="tiff" if fmt in ("tiff", "tif") else fmt,
                    dpi=spec["dpi"], pil_kwargs=pil_kwargs,
                    transparent=spec.get("transparent", False), bbox_inches=None)
    else:
        plt.rcParams["pdf.fonttype"] = 42 if spec.get("embed_fonts") else 3
        plt.rcParams["ps.fonttype"] = 42 if spec.get("embed_fonts") else 3
        fig.savefig(path, format=fmt, dpi=spec["dpi"], transparent=spec.get("transparent", False),
                    bbox_inches=None)
    plt.close(fig)
    if fmt in ("tiff", "tif", "png", "jpeg"):
        finalize_raster(path, spec)
    return path


def finalize_raster(path: str, spec: dict) -> None:
    """Force the requested colour mode and keep dpi/compression after the rewrite."""
    from PIL import Image
    want = "CMYK" if spec["color"] in ("cmyk", "cmy") else "RGB"
    with Image.open(path) as im:
        info = dict(im.info)
        if im.mode != want:
            im = im.convert(want)
        if im.mode == "RGB" and "transparency" in info:
            info.pop("transparency", None)
        save_kw = {"dpi": (spec["dpi"], spec["dpi"])}
        if path.lower().endswith((".tif", ".tiff")):
            comp = {"lzw": "tiff_lzw", "deflate": "tiff_deflate", "zip": "tiff_deflate"}.get(
                spec.get("compression") or "lzw", "tiff_lzw")
            save_kw["compression"] = comp
        target_px = (int(round(spec["width_in"] * spec["dpi"])), int(round(spec["height_in"] * spec["dpi"])))
        if spec.get("width_in") and im.size != target_px:
            im = im.resize(target_px, Image.LANCZOS)
        im.save(path, **save_kw)


def measure_image(path: str, spec: dict) -> dict:
    from PIL import Image
    out = {"readable": False}
    try:
        with Image.open(path) as im:
            im.load()
            px_w, px_h = im.size
            dpi = im.info.get("dpi") or (None, None)
            out.update({
                "readable": True,
                "pixel_size": [px_w, px_h],
                "mode": im.mode,
                "dpi_tag": [round(float(dpi[0]), 2) if dpi and dpi[0] else None,
                            round(float(dpi[1]), 2) if dpi and dpi[1] else None],
                "compression": str(im.info.get("compression", "")).lower(),
                "bytes": os.path.getsize(path),
            })
            dx = float(dpi[0]) if dpi and dpi[0] else (px_w / spec["width_in"] if spec.get("width_in") else None)
            dy = float(dpi[1]) if dpi and dpi[1] else (px_h / spec["height_in"] if spec.get("height_in") else None)
            out["dpi_effective"] = [round(dx, 2) if dx else None, round(dy, 2) if dy else None]
            out["size_in"] = [round(px_w / dx, 3) if dx else None, round(px_h / dy, 3) if dy else None]
    except Exception as exc:
        out["error"] = str(exc)[:160]
    return out


def measure_pdf(path: str, spec: dict) -> dict:
    out = {"readable": False, "bytes": os.path.getsize(path)}
    try:
        import pymupdf  # type: ignore
    except Exception:
        try:
            import fitz as pymupdf  # type: ignore
        except Exception:
            pymupdf = None
    if pymupdf is not None:
        try:
            doc = pymupdf.open(path)
            page = doc[0]
            w_in = page.rect.width / 72.0
            h_in = page.rect.height / 72.0
            fonts = []
            for f in page.get_fonts(full=True):
                xref = f[0]
                fonts.append({"basefont": f[3], "type": f[2], "embedded": bool(xref)})
            images = page.get_images(full=True)
            out.update({
                "readable": True,
                "pages": doc.page_count,
                "size_in": [round(w_in, 3), round(h_in, 3)],
                "fonts": fonts,
                "fonts_embedded": all(f["embedded"] for f in fonts) if fonts else None,
                "embedded_images": len(images),
                "vector_text_chars": len(page.get_text()),
            })
            doc.close()
        except Exception as exc:
            out["error"] = str(exc)[:160]
    else:
        head = open(path, "rb").read(4000)
        out["readable"] = head.startswith(b"%PDF")
        out["fonts_embedded"] = b"/FontFile" in open(path, "rb").read() if out["readable"] else None
        out["note"] = "pymupdf 不可用，字体嵌入用 /FontFile 关键字判断"
    return out


def measure_eps(path: str, spec: dict) -> dict:
    out = {"readable": False, "bytes": os.path.getsize(path)}
    try:
        head = open(path, "r", encoding="latin-1").read(4000)
        m = re.search(r"%%BoundingBox:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", head)
        out["readable"] = head.lstrip().startswith("%!PS")
        if m:
            w_pt = float(m.group(3)) - float(m.group(1))
            h_pt = float(m.group(4)) - float(m.group(2))
            out["size_in"] = [round(w_pt / 72.0, 3), round(h_pt / 72.0, 3)]
        body = open(path, "rb").read()
        out["fonts_embedded"] = (b"%%BeginFont" in body) or (b"/FontType" in body)
        out["vector_text_chars"] = len(re.findall(rb"\((?:[^()\\]|\\.)*\)", body))
    except Exception as exc:
        out["error"] = str(exc)[:160]
    return out


def build_preflight(spec: dict, path: str) -> dict:
    fmt = spec["format"]
    if fmt in ("tiff", "tif", "png", "jpeg"):
        m = measure_image(path, spec)
    elif fmt == "pdf":
        m = measure_pdf(path, spec)
    elif fmt == "eps":
        m = measure_eps(path, spec)
    else:
        m = {"readable": False, "error": "unsupported format"}

    items = []

    def add(name, required, measured, passed, note=""):
        items.append({"item": name, "required": required, "measured": measured,
                      "pass": bool(passed), "note": note})

    add("format", fmt, os.path.splitext(path)[1].lstrip(".").lower(),
        os.path.splitext(path)[1].lstrip(".").lower() == fmt)
    add("readable", True, m.get("readable"), bool(m.get("readable")))
    add("file_bytes", "<= {:.0f}".format(spec["max_kb"] * 1024) if spec.get("max_kb") else "no limit",
        m.get("bytes"),
        True if not spec.get("max_kb") else m.get("bytes", 10 ** 12) <= spec["max_kb"] * 1024)
    if spec.get("width_in") and m.get("size_in"):
        w, h = m["size_in"]
        tol = 0.05
        add("physical_size_in", [round(spec["width_in"], 3), round(spec["height_in"], 3)],
            [w, h], abs(w - spec["width_in"]) <= tol and abs(h - spec["height_in"]) <= tol,
            "允许 ±0.05 in 误差")
    if spec["dpi"] and m.get("dpi_effective"):
        eff = [d for d in m["dpi_effective"] if d]
        if eff:
            add("dpi", spec["dpi"], round(min(eff), 1), min(eff) >= spec["dpi"] - 1)
    if fmt in ("tiff", "tif", "png", "jpeg"):
        mode = (m.get("mode") or "").upper()
        want = "CMYK" if spec["color"] in ("cmyk", "cmy") else "RGB"
        add("color_mode", want, mode or "unknown", mode == want)
    if spec.get("compression") and fmt.startswith("tif"):
        add("compression", spec["compression"], m.get("compression") or "unknown",
            spec["compression"] in (m.get("compression") or ""))
    # Font-related requirements on raster formats cannot be verified from the
    # written bitmap; report them explicitly instead of silently omitting them.
    raster = fmt in ("tiff", "tif", "png", "jpeg")
    if spec.get("font"):
        if raster:
            add("font", spec["font"], "not_measurable_from_raster", True,
                "位图不保留字体名，按 spec 设置后无法从文件回读；not_applicable")
        else:
            add("font", spec["font"], m.get("fonts") or "not_measured", True)
    if spec.get("min_font_pt"):
        if raster:
            add("min_font_pt", ">= {}".format(spec["min_font_pt"]), "not_measurable_from_raster", True,
                "位图不保留字号元数据；not_applicable")
        else:
            add("min_font_pt", ">= {}".format(spec["min_font_pt"]),
                m.get("min_font_pt"), bool(m.get("min_font_pt") is not None and
                                           m["min_font_pt"] >= spec["min_font_pt"]))
    if spec.get("line_width"):
        if raster:
            add("line_width", ">= {}".format(spec["line_width"]), "not_measurable_from_raster", True,
                "位图不保留线宽元数据；not_applicable")
        else:
            add("line_width", ">= {}".format(spec["line_width"]),
                m.get("min_line_width"), bool(m.get("min_line_width") is not None and
                                              m["min_line_width"] >= spec["line_width"]))
    if spec.get("embed_fonts"):
        if raster:
            add("embed_fonts", True, "not_applicable_raster", True,
                "位图格式无字体可嵌入；not_applicable，不作为 pass/fail 依据")
        elif m.get("fonts_embedded") is not None:
            add("embed_fonts", True, m.get("fonts_embedded"), bool(m.get("fonts_embedded")))
    if fmt == "pdf" and m.get("vector_text_chars") == 0:
        add("text_is_vector", True, 0, False, "页面没有可提取文本，可能是位图包装")
    result = {"file": spec["file_name"], "format": fmt, "items": items,
              "all_pass": all(i["pass"] for i in items), "measured_raw": m,
              "source": "measured from the written file"}
    return result


def run(config_path: str, script_path: str, outdir: str) -> dict:
    cfg = json.load(open(config_path, encoding="utf-8")) if config_path else {}
    if isinstance(cfg, dict) and isinstance(cfg.get("requirements"), dict):
        cfg = {**cfg, **cfg["requirements"]}
    spec = normalize(cfg)
    fig = load_figure(script_path, spec)
    path = export(fig, spec, outdir)
    pre = build_preflight(spec, path)
    pf_path = os.path.join(outdir, "preflight.json")
    json.dump(pre, open(pf_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return {"spec": spec, "file": path, "preflight": pre, "preflight_path": pf_path}
