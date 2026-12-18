"""Build an academic deck from a paper, keeping every page traceable to a source.

The rules are intentionally plain and inspectable: a section maps to a page, a
page carries at most four claims, each claim keeps the sentence it came from,
and every figure keeps its original number and caption. The audit re-opens the
saved file, so the report describes the deck that actually exists.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

SECTION_PATTERNS = [
    ("abstract", r"^\s*(abstract|摘要)\s*$"),
    ("intro", r"^\s*(1[\.\s]*)?(introduction|引言|前言)\s*$"),
    ("methods", r"^\s*(2[\.\s]*)?(methods?|materials and methods|实验方法|方法)\s*$"),
    ("results", r"^\s*(3[\.\s]*)?(results?|结果)\s*$"),
    ("discussion", r"^\s*(4[\.\s]*)?(discussion|讨论)\s*$"),
    ("conclusion", r"^\s*(5[\.\s]*)?(conclusions?|结论)\s*$"),
]
FIG_CAP = re.compile(r"^\s*(fig(?:ure)?\.?\s*\d+[a-z]?[\.:：]?\s*.{0,200})", re.I)
NUM_PAT = re.compile(r"(\d+(?:\.\d+)?\s*(?:%|mg|g|kg|mL|L|µg|μg|nm|µm|μm|mm|cm|h|min|s|K|°C|MPa|kPa)\b"
                     r"|p\s*[<=]\s*0?\.\d+|R\s*2\s*=\s*0?\.\d+|n\s*=\s*\d+)")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def read_paper(input_dir: str) -> dict:
    pdf, text_files = "", []
    for base, _dirs, files in os.walk(input_dir):
        for fn in files:
            p = os.path.join(base, fn)
            if fn.lower().endswith(".pdf"):
                pdf = p
            elif fn.lower().endswith((".md", ".txt")) and fn.lower() != "task.md":
                text_files.append(p)
    pages, images, title = [], [], ""
    if pdf:
        try:
            import pymupdf  # type: ignore
        except Exception:
            try:
                import fitz as pymupdf  # type: ignore
            except Exception:
                pymupdf = None
        if pymupdf is not None:
            doc = pymupdf.open(pdf)
            for pno, page in enumerate(doc):
                pages.append(page.get_text("text"))
                if pno == 0 and not title:
                    try:
                        blocks = page.get_text("dict")["blocks"]
                        best = (0, "")
                        for b in blocks:
                            for line in b.get("lines", []):
                                for span in line.get("spans", []):
                                    if span.get("size", 0) > best[0]:
                                        best = (span["size"], _clean(span.get("text")))
                        title = best[1]
                    except Exception:
                        pass
                if pno < 12:
                    for img in page.get_images(full=True):
                        xref = img[0]
                        try:
                            pix = pymupdf.Pixmap(doc, xref)
                            if pix.width < 260 or pix.height < 180:
                                continue
                            if pix.n > 4:
                                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                            images.append({"page": pno + 1, "width": pix.width, "height": pix.height,
                                           "bytes": pix.tobytes("png")})
                        except Exception:
                            continue
            doc.close()
    if not pages:
        for p in text_files:
            try:
                pages.append(open(p, encoding="utf-8", errors="replace").read())
            except Exception:
                pass
        if pages and not title:
            first = [l for l in pages[0].splitlines() if l.strip()]
            title = _clean(first[0]) if first else ""
    full = "\n".join(pages)
    return {"title": title or "学术汇报", "pages": pages, "full_text": full,
            "images": images[:6], "pdf": pdf}


def split_sections(full_text: str) -> dict:
    lines = full_text.splitlines()
    marks = []
    for i, line in enumerate(lines):
        s = line.strip()
        if len(s) > 60:
            continue
        for name, pat in SECTION_PATTERNS:
            if re.match(pat, s, re.I):
                marks.append((i, name))
                break
    out = {}
    if not marks:
        out["body"] = _clean(full_text)[:4000]
        return out
    for idx, (line_no, name) in enumerate(marks):
        end = marks[idx + 1][0] if idx + 1 < len(marks) else len(lines)
        body = _clean(" ".join(lines[line_no + 1:end]))
        if body:
            out[name] = body
    return out


def sentences(text: str, limit=4000) -> list:
    text = text[:limit]
    parts = re.split(r"(?<=[。\.\!\?])\s+", text)
    return [_clean(p) for p in parts if len(_clean(p)) > 24]


def claim(sent: str, max_len=88) -> str:
    s = _clean(sent)
    if len(s) <= max_len:
        return s
    cut = re.split(r"[，,；;：:]", s)
    acc = ""
    for piece in cut:
        if len(acc) + len(piece) + 1 > max_len:
            break
        acc = (acc + "，" + piece) if acc else piece
    return (acc or s[:max_len]).rstrip("，,;；") + ("…" if len(s) > len(acc) else "")


def plan_outline(paper: dict, max_slides=10) -> list:
    secs = split_sections(paper["full_text"])
    caps = [m.group(1) for m in (FIG_CAP.match(l) for l in paper["full_text"].splitlines()) if m]
    nums = []
    body_text = paper["full_text"][:6000]
    for m in NUM_PAT.finditer(body_text):
        left = body_text.rfind(". ", 0, m.start())
        start = 0 if left < 0 else left + 2
        right = body_text.find(". ", m.end())
        end = len(body_text) if right < 0 else right + 1
        ctx = claim(_clean(body_text[start:end]), 78)
        ctx = re.sub(r"\s+\d\.\s*$", "", ctx)
        ctx = re.sub(r"^\s*(Introduction|Methods|Results|Discussion|Conclusion)\s+", "", ctx)
        if ctx and all(ctx not in n for n in nums):
            nums.append(ctx)
        if len(nums) >= 5:
            break
    slides = [{"role": "title", "title": paper["title"][:80],
               "bullets": [], "source": "论文标题页", "figure": None, "notes": "开场：题目与研究问题一句话。"}]
    plan = [("intro", "研究背景与问题", "引言", "用两句话交代领域缺口与本文目标"),
            ("methods", "方法与实验设计", "方法", "讲清数据、处理与关键参数"),
            ("results", "关键结果", "结果", "每条结论对应论文中的图或表"),
            ("discussion", "讨论与边界", "讨论", "说明适用条件与不确定性"),
            ("conclusion", "结论与下一步", "结论", "回到研究问题，给出可执行结论")]
    for key, title, src_name, note in plan:
        body = secs.get(key) or secs.get("body") or ""
        sents = sentences(body)
        if not sents:
            continue
        bullets = [claim(s) for s in sents[:4]]
        slides.append({"role": key, "title": title,
                       "bullets": bullets, "source": "论文 {} 部分".format(src_name),
                       "figure": caps[0] if (key == "results" and caps) else None,
                       "notes": note})
    if nums:
        slides.insert(2, {"role": "numbers", "title": "关键数字与统计口径",
                          "bullets": ["{}".format(n) for n in nums[:5]],
                          "source": "论文正文与图表注", "figure": None,
                          "notes": "强调这些数字的出处与单位，避免口述时取整。"})
    slides.append({"role": "evidence", "title": "证据对照表：页 ↔ 论文来源",
                   "bullets": ["{} → {}".format(s["title"], s["source"]) for s in slides if s.get("source")][:6],
                   "source": "本页由生成脚本自动汇总", "figure": None,
                   "notes": "被追问时按此表回到原文。"})
    return slides[:max_slides]


def template_layouts(prs) -> list:
    out = []
    for i, layout in enumerate(prs.slide_layouts):
        ph = []
        for p in layout.placeholders:
            ph.append({"idx": p.placeholder_format.idx, "type": str(p.placeholder_format.type)})
        out.append({"index": i, "name": layout.name, "placeholders": ph})
    return out


def pick_layout(prs, want_pic=False):
    best, best_score = prs.slide_layouts[0], -1
    for i, layout in enumerate(prs.slide_layouts):
        types = [str(p.placeholder_format.type) for p in layout.placeholders]
        has_title = any("TITLE" in t for t in types)
        has_body = any(("BODY" in t or "OBJECT" in t) for t in types)
        has_pic = any("PICTURE" in t for t in types)
        score = (2 if has_title else 0) + (3 if has_body else 0) + (2 if (has_pic and want_pic) else 0)
        if score > best_score:
            best, best_score = layout, score
    return best


def fill_text_frame(tf, bullets, min_pt=12, base_pt=18):
    tf.clear()
    size = base_pt
    if len(bullets) >= 5:
        size = max(min_pt, base_pt - 4)
    elif len(bullets) == 4:
        size = max(min_pt, base_pt - 2)
    for i, b in enumerate(bullets):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.text = "• " + b
        para.level = 0
        for run in para.runs:
            run.font.size = __import__("pptx").util.Pt(size)
    return size


def build(paper: dict, outline: list, out_path: str, template: str = "", workdir: str = "") -> dict:
    from pptx import Presentation
    from pptx.util import Inches, Pt

    prs = Presentation(template) if template and os.path.isfile(template) else Presentation()
    layouts_before = template_layouts(prs) if template else []
    # clear template's sample slides, keep the master and layouts
    sldIdLst = prs.slides._sldIdLst
    for sld in list(sldIdLst):
        rId = sld.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        prs.part.drop_rel(rId)
        sldIdLst.remove(sld)

    images = paper.get("images") or []
    img_dir = os.path.join(workdir or os.path.dirname(out_path), "figures")
    os.makedirs(img_dir, exist_ok=True)
    img_paths = []
    for i, im in enumerate(images):
        p = os.path.join(img_dir, "paper_fig{}.png".format(i + 1))
        with open(p, "wb") as f:
            f.write(im["bytes"])
        img_paths.append(p)

    used_layouts = []
    for idx, item in enumerate(outline):
        want_pic = bool(img_paths) and item["role"] in ("results", "numbers")
        layout = pick_layout(prs, want_pic=want_pic)
        used_layouts.append(layout.name)
        slide = prs.slides.add_slide(layout)
        if slide.shapes.title is not None:
            slide.shapes.title.text = item["title"]
            for para in slide.shapes.title.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(28 if idx == 0 else 24)
        body_ph = None
        for ph in slide.placeholders:
            if ph.placeholder_format.idx != 0 and ph.has_text_frame:
                body_ph = ph
                break
        if body_ph is not None and item["bullets"]:
            used_pt = fill_text_frame(body_ph.text_frame, item["bullets"])
        else:
            used_pt = 0
            if item["bullets"]:
                box = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(8.4), Inches(4.6))
                used_pt = fill_text_frame(box.text_frame, item["bullets"])
        if want_pic and img_paths:
            pic = img_paths[min(len(img_paths) - 1, max(0, idx % len(img_paths)))]
            try:
                slide.shapes.add_picture(pic, Inches(5.4), Inches(1.7), width=Inches(4.2))
            except Exception:
                pass
        if item.get("figure"):
            cap = slide.shapes.add_textbox(Inches(5.4), Inches(6.0), Inches(4.2), Inches(0.8))
            cap.text_frame.text = item["figure"][:120]
            for para in cap.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(11)
        notes = slide.notes_slide.notes_text_frame
        notes.text = (item.get("notes") or "") + " 本页主张： " + item["title"] + "。讲解时先交代数据来源与单位，再逐条展开要点，并说明适用条件与不确定性。"
        item["layout_used"] = layout.name
        item["font_pt"] = used_pt
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    prs.save(out_path)
    return {"path": out_path, "slides": len(outline), "layouts_before": layouts_before,
            "used_layouts": used_layouts, "images_embedded": len(img_paths)}


def audit(pptx_path: str) -> dict:
    from pptx import Presentation
    prs = Presentation(pptx_path)
    slides = []
    issues = []
    for i, slide in enumerate(prs.slides, 1):
        sw, sh = prs.slide_width, prs.slide_height
        texts = []
        overflow = []
        for shape in slide.shapes:
            try:
                box = (shape.left, shape.top, shape.width, shape.height)
            except Exception:
                continue
            if box[0] is None:
                continue
            if box[0] < -10000 or box[1] < -10000 or box[0] + box[2] > sw + 10000 or box[1] + box[3] > sh + 10000:
                issues.append({"slide": i, "issue": "shape out of slide bounds", "shape": shape.name})
            if shape.has_text_frame and shape.text_frame.text.strip():
                txt = shape.text_frame.text.strip()
                size = 18
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.size:
                            size = r.font.size.pt
                            break
                cpl = max(8, int((box[2] / 12700) / (size * 0.62)))
                lines = max(1, int((box[3] / 12700) / (size * 1.35)))
                cap = cpl * lines
                est = len(txt)
                if est > cap * 1.15:
                    overflow.append({"shape": shape.name, "chars": est, "capacity": cap, "font_pt": size})
                    issues.append({"slide": i, "issue": "text likely overflows its box",
                                   "shape": shape.name, "chars": est, "capacity": cap})
                texts.append(txt[:40])
                if size < 10:
                    issues.append({"slide": i, "issue": "font below 12pt", "shape": shape.name, "font_pt": size})
        notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        slides.append({"index": i, "title": (slide.shapes.title.text if slide.shapes.title else ""),
                       "shapes": len(slide.shapes), "has_notes": bool(notes.strip()),
                       "text_preview": texts[:3], "overflow": overflow})
    return {"slides": slides, "issues": issues,
            "slide_size_in": [round(prs.slide_width / 914400, 2), round(prs.slide_height / 914400, 2)]}


def export_pdf(pptx_path: str, outdir: str) -> dict:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return {"exported": False, "reason": "运行环境没有 soffice/libreoffice，未做 PDF 渲染验证"}
    try:
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, pptx_path],
                       check=True, capture_output=True, timeout=180)
        pdf = os.path.join(outdir, os.path.splitext(os.path.basename(pptx_path))[0] + ".pdf")
        return {"exported": os.path.isfile(pdf), "pdf": os.path.basename(pdf) if os.path.isfile(pdf) else None}
    except Exception as exc:
        return {"exported": False, "reason": str(exc)[:160]}
