# -*- coding: utf-8 -*-
"""
Build the 15-minute defense slide deck (pptx, RTL Persian) -- v3.

v3 changes:
  * purple -> blue color spectrum theme (dark violet hero, gradient title bars)
  * every figure in results/figs is used (6 figures, incl. 2 new slides)
  * title-bar numbers are Latin digits (1, 2, 3 ...)
  * closing slide: no "ready for questions" text (said orally)
  * bidi safety from v2 kept: LRM around Latin/numeric parentheses,
    pure-Latin paragraphs LTR, lang tags, multi-line support.

Usage:  python slides/build_slides.py
Output: slides/fair_conformal_slides.pptx
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
FIG = Path(__file__).resolve().parent / "assets"
OUT = Path(__file__).resolve().parent / "fair_conformal_slides.pptx"

FONT = "Vazirmatn"   # formal Persian font (install from slides/fonts/)
SIZE_SCALE = 1.12        # bump readable sizes for the projector

# ---------------- purple -> blue spectrum palette ----------------
DEEP = RGBColor(0x19, 0x0B, 0x2E)      # deepest violet (hero bg)
PURPLE = RGBColor(0x3A, 0x1D, 0x6E)    # deep purple
INDIGO = RGBColor(0x33, 0x2C, 0xA6)    # indigo
BLUE = RGBColor(0x1F, 0x4E, 0x9E)       # blue
ACCENT = RGBColor(0x6D, 0x3F, 0xD1)     # deep violet (text accents)
ACCENT2 = RGBColor(0x35, 0x5F, 0xD0)    # deep blue (text accents)
LIGHT = RGBColor(0xF4, 0xF1, 0xFB)       # lavender card
LIGHTER = RGBColor(0xED, 0xE7, 0xFB)
INK = RGBColor(0x1C, 0x24, 0x30)
MUTED = RGBColor(0x5B, 0x6A, 0x7A)
GREEN = RGBColor(0x1E, 0x7A, 0x46)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xC9, 0xD4, 0xF2)        # pale text on dark
PALE2 = RGBColor(0x9F, 0xAE, 0xE0)

FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
_LRM = "\u200e"


def _has_fa(text: str) -> bool:
    """True if the string contains Persian/Arabic letters."""
    return any("\u0600" <= ch <= "\u06FF" and ch.isalpha() for ch in text)


def _fix_bidi(text: str) -> str:
    """In mixed Persian text, wrap Latin/numeric parenthetical groups with
    LRM marks so that brackets never mirror wrongly in PowerPoint."""
    if not _has_fa(text):
        return text
    import re

    def repl(m):
        g = m.group(0)
        inner = g[1:-1]
        if _has_fa(inner):
            return g          # Persian inside -> normal RTL parentheses
        if inner == "" or any(ch.isdigit() or (ch.isascii() and ch.isalpha()) for ch in inner):
            return _LRM + g + _LRM
        return g

    return re.sub(r"\([^()]*\)", repl, text)


def _set_rtl(paragraph, rtl=True):
    pPr = paragraph._p.get_or_add_pPr()
    if rtl:
        pPr.set("rtl", "1")
    elif "rtl" in pPr.attrib:
        del pPr.attrib["rtl"]
    return paragraph


def _set_font(run, size=18, bold=False, color=INK, italic=False,
              font=FONT, lang="fa-IR", scale=True):
    if scale:
        size = round(size * SIZE_SCALE)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = font
    rPr = run._r.get_or_add_rPr()
    rPr.set("lang", lang)
    cs = rPr.find(qn("a:cs"))
    if cs is None:
        cs = rPr.makeelement(qn("a:cs"), {})
        rPr.append(cs)
    cs.set("typeface", font)


def add_box(slide, x, y, w, h, fill=None, line=None, radius=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE
                                 if radius else MSO_SHAPE.RECTANGLE,
                                 Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(1)
    shp.shadow.inherit = False
    return shp


def add_grad_box(slide, x, y, w, h, c1, c2, angle=0):
    """Rectangle with a two-stop horizontal gradient c1 (right) -> c2 (left)."""
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                 Inches(w), Inches(h))
    shp.line.fill.background()
    shp.shadow.inherit = False
    fill = shp.fill
    fill.gradient()
    try:
        fill.gradient_angle = angle
    except Exception:
        pass
    stops = fill.gradient_stops
    stops[0].color.rgb = c1
    stops[1].color.rgb = c2
    return shp


def add_text(slide, x, y, w, h, lines, align=PP_ALIGN.RIGHT,
             anchor=MSO_ANCHOR.TOP):
    """lines: list of dicts {t, size, bold, color, space_after, space_before,
    bullet, ltr} -- ltr=True forces a left-to-right paragraph."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    # shrink text on overflow (PowerPoint recomputes on open).
    # IMPORTANT: bodyPr allows exactly ONE autofit child; python-pptx adds
    # <a:spAutoFit/> by default, so remove it before adding <a:normAutofit/>.
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    if bodyPr is not None:
        for tag in ("a:spAutoFit", "a:noAutofit"):
            el = bodyPr.find(qn(tag))
            if el is not None:
                bodyPr.remove(el)
        if bodyPr.find(qn("a:normAutofit")) is None:
            bodyPr.append(bodyPr.makeelement(qn("a:normAutofit"), {}))
    first = True
    for ln in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        ltr = ln.get("ltr", False) or not _has_fa(ln["t"])
        _set_rtl(p, rtl=not ltr)
        p.alignment = ln.get("align", align)
        if ln.get("space_after") is not None:
            p.space_after = Pt(ln["space_after"])
        if ln.get("space_before") is not None:
            p.space_before = Pt(ln["space_before"])
        # Normalize all Persian/Arabic digits to ASCII for a consistent academic deck.
        text = _fix_bidi(ln["t"]).translate(FA_DIGITS)
        if ln.get("bullet"):
            text = "• " + text
        parts = text.split("\n")
        for k, part in enumerate(parts):
            if k > 0:
                p2 = tf.add_paragraph()
                ltr2 = ln.get("ltr", False) or not _has_fa(part)
                _set_rtl(p2, rtl=not ltr2)
                p2.alignment = ln.get("align", align)
                p2.space_after = Pt(ln.get("space_after") or 0)
                r2 = p2.add_run()
                r2.text = part
                _set_font(r2, size=ln.get("size", 18), bold=ln.get("bold", False),
                          color=ln.get("color", INK), italic=ln.get("italic", False),
                          lang="fa-IR" if not ltr2 else "en-US")
            else:
                r = p.add_run()
                r.text = part
                _set_font(r, size=ln.get("size", 18), bold=ln.get("bold", False),
                          color=ln.get("color", INK), italic=ln.get("italic", False),
                          lang="fa-IR" if not ltr else "en-US")
    return tb


def add_title_bar(slide, title, num=None):
    add_grad_box(slide, 0, 0, 13.333, 0.95, PURPLE, BLUE, angle=0)
    add_text(slide, 0.45, 0.12, 11.3, 0.72,
             [dict(t=title, size=27, bold=True, color=WHITE)],
             anchor=MSO_ANCHOR.MIDDLE)
    if num is not None:
        # Latin numeral badge on the LEFT end of the bar
        add_text(slide, 11.85, 0.19, 1.15, 0.56,
                 [dict(t=str(num), size=22, bold=True, color=PALE,
                       align=PP_ALIGN.CENTER, ltr=True)],
                 anchor=MSO_ANCHOR.MIDDLE)


def add_footer(slide, page):
    add_text(slide, 0.4, 7.05, 6.0, 0.35,
             [dict(t="Fair Conformal — گزارش پروژه", size=10, color=MUTED)],
             align=PP_ALIGN.LEFT)
    add_text(slide, 11.9, 7.05, 1.0, 0.35,
             [dict(t=str(page), size=10, color=MUTED,
                   align=PP_ALIGN.RIGHT, ltr=True)])


def add_picture_fit(slide, fname, x, y, w, h):
    fp = FIG / fname
    if not fp.exists():
        add_text(slide, x, y, w, h, [dict(t=f"[missing: {fname}]", size=12, color=MUTED, ltr=True)])
        return None
    from PIL import Image
    iw, ih = Image.open(fp).size
    ar = iw / ih
    box_ar = w / h
    if ar > box_ar:
        pw, ph = w, w / ar
    else:
        ph, pw = h, h * ar
    px = x + (w - pw) / 2
    py = y + (h - ph) / 2
    return slide.shapes.add_picture(str(fp), Inches(px), Inches(py),
                                    Inches(pw), Inches(ph))


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def table(slide, x, y, w, h, data, col_widths=None, fs=13,
          highlight=None, header_fill=None):
    header_fill = header_fill or PURPLE
    rows, cols = len(data), len(data[0])
    shp = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shp.table
    if col_widths:
        for j, cw in enumerate(col_widths):
            tbl.columns[j].width = Inches(cw)
    for i in range(rows):
        for j in range(cols):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.04)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            txt = _fix_bidi(str(data[i][j])).translate(FA_DIGITS)
            ltr = not _has_fa(txt)
            _set_rtl(p, rtl=not ltr)
            r = p.add_run()
            r.text = txt
            if i == 0:
                _set_font(r, size=fs - 1, bold=True, color=WHITE,
                          lang="fa-IR" if _has_fa(txt) else "en-US", scale=False)
                cell.fill.solid(); cell.fill.fore_color.rgb = header_fill
            else:
                bold = highlight is not None and (i, j) in highlight
                _set_font(r, size=fs, bold=bold, color=INK,
                          lang="fa-IR" if _has_fa(txt) else "en-US", scale=False)
                cell.fill.solid()
                cell.fill.fore_color.rgb = LIGHT if i % 2 == 0 else WHITE
                if bold:
                    cell.fill.fore_color.rgb = LIGHTER
    return tbl


# ==========================================================================
def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 1. Cover
    s = new_slide(prs)
    add_grad_box(s, 0, 0, 13.333, 7.5, DEEP, INDIGO, angle=0)
    add_grad_box(s, 0, 4.62, 13.333, 0.06, ACCENT, ACCENT2, angle=0)
    add_text(s, 0.9, 0.9, 11.5, 1.55,
             [dict(t="بازتولید محدود و گسترش «مجموعه‌های پیش‌بینی منصفانه»",
                   size=30, bold=True, color=WHITE, align=PP_ALIGN.CENTER),
              dict(t="از طریق بهینه‌سازی چندهدفهٔ ابرپارامتر", size=24, bold=True,
                   color=WHITE, align=PP_ALIGN.CENTER, space_before=8)])
    add_text(s, 1.2, 2.75, 10.9, 0.75,
             [dict(t="Fair Prediction Sets through Multi-Objective Hyperparameter Optimization",
                   size=16, color=PALE2, italic=True, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 3.55, 10.3, 0.9,
             [dict(t="García-Galindo · López-De-Castro · Armañanzas — Machine Learning 114:27 (2025)",
                   size=14, color=PALE, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 5.0, 10.3, 1.4,
             [dict(t="کیمیا بهاری", size=21, bold=True, color=WHITE, align=PP_ALIGN.CENTER),
              dict(t="مبانی یادگیری آماری (شناسایی الگو) — استاد: دکتر محمدعلی تبرزد",
                   size=13, color=PALE, space_before=8, align=PP_ALIGN.CENTER),
              dict(t="Article DOI: https://doi.org/10.1007/s10994-024-06721-w", size=12, color=PALE2,
                   space_before=7, align=PP_ALIGN.CENTER, ltr=True),
              dict(t="Project repository: https://github.com/KimiaBahari/fair-conformal", size=12, color=PALE2,
                   space_before=4, align=PP_ALIGN.CENTER, ltr=True)])

    # 2. Problem and objective
    s = new_slide(prs)
    add_title_bar(s, "مسئله: کوچک بودن در برابر انصاف پوشش", 1)
    add_text(s, 0.55, 1.12, 12.2, 0.75,
             [dict(t="پیش‌بینی هم‌نوا به‌جای یک برچسب، مجموعه‌ای از برچسب‌های محتمل می‌دهد.",
                   size=20, bold=True, color=PURPLE)])
    add_box(s, 6.9, 2.05, 5.85, 1.65, fill=LIGHT, line=ACCENT, radius=0.1)
    add_text(s, 7.15, 2.18, 5.35, 1.35,
             [dict(t="کارایی — f1", size=18, bold=True, color=INDIGO),
              dict(t="میانگین اندازهٔ مجموعهٔ پیش‌بینی؛ کمینه شود.", size=15)])
    add_box(s, 0.58, 2.05, 5.85, 1.65, fill=LIGHT, line=ACCENT, radius=0.1)
    add_text(s, 0.83, 2.18, 5.35, 1.35,
             [dict(t="شکاف پوشش — f2", size=18, bold=True, color=INDIGO),
              dict(t="میانگین اختلاف مطلق پوشش گروه ممتاز و سایر گروه‌ها، برحسب واحد درصد؛ کمینه شود.", size=14)])
    add_text(s, 0.6, 4.0, 12.1, 1.5,
             [dict(t="این هدف‌ها می‌توانند با هم تعارض داشته باشند؛ NSGA-II به‌جای یک جواب واحد، جبهه‌ای از مصالحه‌ها می‌سازد.",
                   size=19, bold=True, color=ACCENT),
              dict(t="تضمین conformal استاندارد حاشیه‌ای است؛ هدف f2 به‌تنهایی تضمین پوشش شرطی یا برابری کامل گروه‌ها نیست.",
                   size=15, color=MUTED, space_before=8)])
    add_footer(s, 2)

    # 3. Corrected split
    s = new_slide(prs)
    add_title_bar(s, "پروتکل تقسیم داده — اصلاح‌شده", 2)
    add_text(s, 0.55, 1.12, 12.2, 0.75,
             [dict(t="نسبت نهایی: ۴۰٪ proper-train · ۱۰٪ calibration · ۲۵٪ validation · ۲۵٪ test",
                   size=19, bold=True, color=PURPLE)])
    data = [["بخش", "نسبت کل", "کاربرد"],
            ["Proper-train", "40%", "برازش classifier"],
            ["Calibration", "10%", "محاسبهٔ آستانهٔ conformal"],
            ["Validation", "25%", "محاسبهٔ اهداف و جست‌وجوی NSGA-II"],
            ["Test", "25%", "ارزیابی نهایی؛ دخالتی در انتخاب ندارد"]]
    table(s, 0.55, 2.0, 7.7, 3.5, data, col_widths=[2.0, 1.5, 4.2], fs=13)
    add_box(s, 8.55, 2.0, 4.2, 3.5, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 8.8, 2.2, 3.7, 3.05,
             [dict(t="خطای نسخهٔ اولیه", size=17, bold=True, color=INDIGO),
              dict(t="از ۷۵٪ باقی‌مانده، validation اشتباهاً ۲۵٪ گرفته می‌شد؛ یعنی ۱۸٫۷۵٪ کل.", size=14),
              dict(t="تقسیم اصلاح‌شده: از همان ۷۵٪، یک‌سوم validation و دوسوم train+calibration؛ سپس train+cal با نسبت ۸۰/۲۰.", size=14, space_before=6),
              dict(t="COMPAS seed=1: 2884 / 722 / 1804 / 1804", size=13, bold=True, color=ACCENT2, space_before=8, ltr=True)])
    add_text(s, 0.6, 5.8, 12.1, 0.7,
             [dict(t="تقسیم‌ها stratified روی زوج (label, sensitive group) هستند؛ نتایج split قدیمی کنار گذاشته شدند.",
                   size=14, color=MUTED)])
    add_footer(s, 3)

    # 4. Scope and seed counts
    s = new_slide(prs)
    add_title_bar(s, "دامنهٔ اجرا و شمار seedها", 3)
    add_text(s, 0.55, 1.12, 12.2, 0.65,
             [dict(t="ماتریس اجراشده ۲×۳ است: {hinge, APS} × {logit, tree, GB}؛ RF اجرا نشده.",
                   size=18, bold=True, color=PURPLE)])
    data = [["دیتاست", "Classifier", "Hinge seeds", "APS seeds"],
            ["COMPAS", "Logit", "10", "5"],
            ["COMPAS", "Tree", "10", "5"],
            ["COMPAS", "GB", "5", "5"],
            ["Adult", "Logit", "10", "5"],
            ["Adult", "Tree", "10", "5"],
            ["Adult", "GB", "3", "3"]]
    table(s, 0.8, 2.0, 7.3, 4.4, data, col_widths=[1.8, 2.0, 1.6, 1.6], fs=13)
    add_box(s, 8.55, 2.0, 4.2, 4.4, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 8.8, 2.2, 3.7, 3.9,
             [dict(t="دامنه و محدودیت", size=17, bold=True, color=INDIGO),
              dict(t="• ماتریس کامل 2×3 روی Adult و COMPAS اجرا شد", size=14),
              dict(t="• Diabetes/tree/hinge: 3 seed؛ سایر سلول‌های Diabetes اجرا نشدند", size=14),
              dict(t="• Nursery و Random Forest اجرا نشدند", size=14),
              dict(t="• اغلب اجراها pop=20, gen=15؛ دو اجرای COMPAS با cap=50/200 روی seed=1 زودتر متوقف شدند", size=14),
              dict(t="• دامنه، بازتولید محدود است و نه بازتولید کامل مقاله", size=14, bold=True, color=ACCENT)])
    add_footer(s, 4)

    # 5. Coverage and baseline pathology
    s = new_slide(prs)
    add_title_bar(s, "پوشش حاشیه‌ای در مجموعهٔ آزمون", 4)
    data = [["مدل / داده / score", "Coverage test, α=0.10"],
            ["COMPAS / logit / hinge", "0.891"],
            ["COMPAS / tree / hinge", "0.895"],
            ["Adult / logit / hinge", "0.899"],
            ["Adult / tree / hinge", "0.901"]]
    table(s, 0.55, 1.45, 6.1, 3.4, data, col_widths=[3.8, 2.3], fs=13)
    add_box(s, 7.0, 1.45, 5.75, 3.4, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 7.25, 1.68, 5.25, 2.95,
             [dict(t="احتیاط دربارهٔ COMPAS/tree baseline", size=17, bold=True, color=INDIGO),
              dict(t="Standard baseline: پوشش test=0.9783 و اندازهٔ مجموعه=1.9401 از 2 کلاس.", size=15),
              dict(t="تقریباً همهٔ کلاس‌ها پیش‌بینی می‌شوند؛ پوشش بالا به‌تنهایی کیفیت یا انصاف بهتر را ثابت نمی‌کند.", size=14, color=ACCENT, space_before=6)])
    add_text(s, 0.6, 5.15, 12.1, 1.15,
             [dict(t="Coverageهای بالا میانگین‌های نمونه‌ای‌اند؛ برای COMPAS، calibration در split مثال 722 مشاهده دارد. پوشش حاشیه‌ای را با برابری گروهی اشتباه نگیریم.",
                   size=15, color=MUTED)])
    add_footer(s, 5)

    # 6. Corrected HV table and charts
    s = new_slide(prs)
    add_title_bar(s, "Hypervolume روی validation — corrected split", 5)
    data = [["داده", "Logit/H", "Logit/A", "Tree/H", "Tree/A", "GB/H", "GB/A"],
            ["COMPAS", "0.8395\n(n=10)", "0.7108\n(n=5)", "0.9242\n(n=10)", "0.8012\n(n=5)", "0.9948\n(n=5)", "0.8196\n(n=5)"],
            ["Adult", "0.6871\n(n=10)", "0.5902\n(n=5)", "0.9423\n(n=10)", "0.9259\n(n=5)", "0.6141\n(n=3)", "1.0026\n(n=3)"]]
    table(s, 0.45, 1.2, 12.45, 2.0, data,
          col_widths=[1.55, 1.82, 1.82, 1.82, 1.82, 1.82, 1.80], fs=12)
    add_picture_fit(s, "hv_barplot_compas.png", 0.65, 3.45, 5.9, 2.7)
    add_picture_fit(s, "hv_barplot_adult.png", 6.8, 3.45, 5.9, 2.7)
    add_text(s, 0.55, 6.25, 12.2, 0.55,
             [dict(t="H=hinge، A=APS؛ جدول کامل شامل SD: results_splitfix/hv_*_pop20_gen15.csv و گزارش.",
                   size=11.5, color=MUTED, align=PP_ALIGN.CENTER, ltr=True)])
    add_footer(s, 6)

    # 7. Corrected statistical tests
    s = new_slide(prs)
    add_title_bar(s, "آزمون‌های آماری corrected-split", 6)
    data = [["آزمون", "مقایسه", "n مشترک", "p-value"],
            ["Wilcoxon", "COMPAS logit, tree, GB: hinge vs APS", "5 هرکدام", "0.0625 هرکدام"],
            ["Wilcoxon", "Adult logit / tree / GB", "5 / 5 / 3", "0.0625 / 0.625 / 0.25"],
            ["Friedman", "COMPAS hinge / APS", "5 / 5", "0.0743 / 0.0224"],
            ["Friedman", "Adult hinge / APS", "3 / 3", "0.2636 / 0.0498"]]
    table(s, 0.55, 1.35, 12.2, 3.1, data, col_widths=[1.7, 6.0, 2.0, 2.5], fs=12)
    add_box(s, 0.7, 4.8, 11.9, 1.65, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.95, 5.0, 11.4, 1.2,
             [dict(t="نکتهٔ تفسیر", size=16, bold=True, color=INDIGO),
              dict(t="برای Wilcoxon دوطرفه با n=5، کمترین p دقیقِ قابل‌دستیابی 0.0625 است؛ پس این مقدار نشانهٔ کافی‌نبودن قدرت آزمون با پنج seed است، نه اثبات تفاوت. Friedman با n=3 و p=0.0498 شکننده است. همهٔ آزمون‌ها اکتشافی و بدون تعدیل چندگانه‌اند.", size=14)])
    add_footer(s, 7)

    # 8. Adult GB APS validation-test tradeoff
    s = new_slide(prs)
    add_title_bar(s, "Adult / GB / APS: مصالحهٔ validation و test", 7)
    data = [["شاخص", "Validation-selected APS/GB", "GB standard baseline"],
            ["f1 test: set size", "1.6532 (SD 0.0107)", "1.4982 (SD 0.0193)"],
            ["f2 test: coverage gap (%)", "0.4202 (SD 0.2153)", "2.1877 (SD 1.0486)"],
            ["Coverage test", "0.9019 (SD 0.0015)", "0.8972 (SD 0.0060)"],
            ["Seeds", "3", "3"]]
    table(s, 0.55, 1.35, 12.2, 2.8, data, col_widths=[3.1, 4.6, 4.5], fs=12)
    add_box(s, 0.65, 4.45, 12.0, 1.95, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.9, 4.62, 11.5, 1.5,
             [dict(t="برداشت محتاطانه", size=16, bold=True, color=INDIGO),
              dict(t="نقطهٔ کمترین f2 در هر seed فقط با validation انتخاب شد. روی test، شکاف 2.1877٪ به 0.4202٪ رسید، در برابر حدود 10.3٪ افزایش set size (1.4982→1.6532). اما f2 validation≈0.0029٪ و test≈0.4202٪؛ این هشدارِ خوش‌بینی/انتخاب روی validation است، نه اثبات قطعی overfit، و فقط سه seed داریم.", size=14)])
    add_footer(s, 8)

    # 9. Case study budget/no-budget
    s = new_slide(prs)
    add_title_bar(s, "مطالعهٔ موردی Adult/tree — انتخاب با validation", 8)
    add_text(s, 0.55, 1.08, 12.2, 0.65,
             [dict(t="در هر seed کمترین f2 روی validation انتخاب شد؛ حالت standard علاوه‌برآن f1≤baseline استاندارد همان seed داشت.",
                   size=15, bold=True, color=PURPLE)])
    data = [["گروه", "Standard budget: cov / size", "بدون بودجه: cov / size", "مقاله: cov / size"],
            ["Male", "0.899 / 1.709", "0.903 / 1.739", "0.903 / 1.733"],
            ["Female", "0.909 / 1.534", "0.908 / 1.561", "0.907 / 1.544"],
            ["Overall", "0.902 / 1.651", "0.905 / 1.681", "0.904 / 1.670"]]
    table(s, 0.55, 2.0, 12.2, 2.5, data, col_widths=[2.0, 3.45, 3.35, 3.4], fs=12)
    add_box(s, 0.65, 4.85, 12.0, 1.5, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.9, 5.02, 11.5, 1.1,
             [dict(t="معنای budget", size=16, bold=True, color=INDIGO),
              dict(t="در حالت بدون بودجه، انتخاب فقط بر کمینه‌سازی شکاف پوشش تکیه دارد. در حالت standard، اندازهٔ مجموعه روی validation از baseline استاندارد فراتر نمی‌رود. نتایج test میانگین پنج seed هستند.", size=14)])
    add_footer(s, 9)

    # 10. Model and score distinctions
    s = new_slide(prs)
    add_title_bar(s, "گسترش‌های روش‌شناختی: APS و Gradient Boosting", 9)
    add_box(s, 6.9, 1.35, 5.85, 4.9, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 7.15, 1.55, 5.35, 4.5,
             [dict(t="APS تصادفی", size=18, bold=True, color=INDIGO),
              dict(t="• امتیاز انطباقیِ تجمعی برای ساخت مجموعه‌های پیش‌بینی", size=14),
              dict(t="• نسخهٔ randomized APS در پیاده‌سازی استفاده شده است", size=14),
              dict(t="• گسترش روش با مقایسهٔ APS و hinge انجام شده است", size=14),
              dict(t="• اعداد HV در کنار اندازهٔ مجموعه و شکاف پوشش تفسیر می‌شوند", size=14, bold=True, color=ACCENT)])
    add_box(s, 0.55, 1.35, 5.85, 4.9, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.8, 1.55, 5.35, 4.5,
             [dict(t="Gradient Boosting", size=18, bold=True, color=INDIGO),
              dict(t="• HistGradientBoostingClassifier با فضای ژنی ۶تایی", size=14),
              dict(t="• classifier افزوده‌شده به چارچوب آزمایش", size=14),
              dict(t="• خروجی‌ها در همان اهداف f1 و f2 ارزیابی شدند", size=14),
              dict(t="• تعداد seed: ۵ روی COMPAS، ۳ روی Adult", size=14, bold=True, color=ACCENT)])
    add_footer(s, 10)

    # 11. Baselines interpretation
    s = new_slide(prs)
    add_title_bar(s, "نتایج خط پایه و مقایسهٔ روش‌ها", 10)
    data = [["تنظیم آزمایش", "پوشش آزمون", "میانگین اندازهٔ مجموعه", "شکاف پوشش (%)", "تعداد seed"],
            ["COMPAS · Tree · Standard CP", "0.9783", "1.9401 / 2", "0.3377", "5"],
            ["Adult · GB · Standard CP", "0.8972", "1.4982", "2.1877", "3"],
            ["Adult · GB · APS منتخب با validation", "0.9019", "1.6532", "0.4202", "3"]]
    table(s, 0.55, 1.55, 12.2, 3.55, data, col_widths=[3.5, 1.7, 2.6, 2.0, 1.6], fs=12)
    add_box(s, 0.7, 5.35, 11.9, 1.05, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.95, 5.47, 11.4, 0.8,
             [dict(t="COMPAS/Tree در این خط پایه مجموعه‌ای نزدیک به مجموعهٔ کامل دوکلاسه تولید می‌کند. در Adult/GB، APS منتخب با validation با افزایش اندازهٔ مجموعه همراه است؛ نمونهٔ سه‌seedی و توصیفی.", size=14, color=INK)])
    add_footer(s, 11)

    # 12. Supplementary corrected-split experiments
    s = new_slide(prs)
    add_title_bar(s, "آزمایش‌های تکمیلی", 11)
    data = [["آزمایش", "دامنه / تعداد اجرا", "نتیجهٔ اصلی"],
            ["Diabetes · Tree · Hinge", "3 seeds · pop=20 · gen=15", "Test: coverage 0.9041 (SD 0.0063); set size 2.0980 (SD 0.0253); f2 1.1730% (SD 0.2924)"],
            ["COMPAS · Tree", "Seed 1 · pop=50 · cap=200 · stopped at gen 15", "Validation HV, shared bounds: 1.0619 → 1.0942 vs. pop=20/gen=15"],
            ["COMPAS · Logit", "Seed 1 · pop=50 · cap=200 · stopped at gen 25", "Validation HV, shared bounds: 0.5675 → 0.6217 vs. pop=20/gen=15"]]
    table(s, 0.55, 1.45, 12.2, 3.8, data, col_widths=[2.5, 3.6, 6.1], fs=12)
    add_box(s, 0.7, 5.6, 11.9, 0.9, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.95, 5.7, 11.4, 0.7,
             [dict(t="نتایج Diabetes و COMPAS با بودجهٔ بالاتر تک‌سلولی/تک‌seedی یا سه‌seedی‌اند؛ به‌عنوان شواهد توصیفی تفسیر شوند.", size=14, color=INK)])
    add_footer(s, 12)

    # 13. Statistical and general limitations
    s = new_slide(prs)
    add_title_bar(s, "محدودیت‌های مطالعه", 12)
    add_text(s, 0.6, 1.3, 5.9, 4.9,
             [dict(t="دامنهٔ داده و مدل", size=19, bold=True, color=INDIGO),
              dict(t="• ماتریس کامل 2×3 فقط برای Adult و COMPAS", size=16),
              dict(t="• Diabetes فقط tree/hinge و 3 seed؛ Nursery و RF اجرا نشدند", size=16),
              dict(t="• داده‌های پاک‌سازی‌شده از مخزن نویسندگان استفاده شدند", size=16),
              dict(t="• دو اجرای COMPAS با تنظیمات درخواستی مقاله، تک‌seedی و زودمتوقف‌شده‌اند", size=16)])
    add_text(s, 6.85, 1.3, 5.9, 4.9,
             [dict(t="اعتبار آماری و تعمیم‌پذیری", size=19, bold=True, color=INDIGO),
              dict(t="• تعداد seedها در سلول‌ها بین 1 و 10 است", size=16),
              dict(t="• آزمون‌های آماری اکتشافی و بدون تعدیل چندگانه‌اند", size=16),
              dict(t="• پوشش گزارش‌شده حاشیه‌ای است و برابری گروهی را تضمین نمی‌کند", size=16),
              dict(t="• نتایج افزوده‌شده توصیفی‌اند، نه شواهد تأییدی", size=16)])
    add_footer(s, 13)

    # 13. Closing summary
    s = new_slide(prs)
    add_title_bar(s, "جمع‌بندی نتایج", 13)
    for i, (head, body, yy) in enumerate([
        ("۱. روش", "NSGA-II یک جبهه از مصالحهٔ اندازهٔ مجموعه و شکاف پوشش می‌سازد.", 1.45),
        ("۲. اصلاح", "نسبت درست ۴۰/۱۰/۲۵/۲۵ است؛ نتایج split قبلی وارد نتیجه‌گیری نشده‌اند.", 2.85),
        ("۳. تفسیر", "نتایج به دامنهٔ آزمایش و تعداد seed وابسته‌اند؛ آزمایش‌های تکمیلی نیز شواهد توصیفی‌اند.", 4.25),
    ]):
        add_box(s, 0.8, yy, 11.75, 1.05, fill=LIGHT, line=ACCENT, radius=0.08)
        add_text(s, 1.05, yy + 0.12, 11.25, 0.82,
                 [dict(t=head, size=16, bold=True, color=INDIGO),
                  dict(t=body, size=15)])
    add_footer(s, 14)

    # 15. Pareto fronts — visual comparison across classifier families
    s = new_slide(prs)
    add_title_bar(s, "جبهه‌های پارتو در دو دیتاست", 14)
    add_text(s, 0.55, 1.08, 12.1, 0.5,
             [dict(t="هر نقطه یک پیکربندی است؛ مصالحهٔ اندازهٔ مجموعه و شکاف پوشش روی validation.", size=15, color=MUTED)])
    add_picture_fit(s, "compas_compare_fronts.png", 0.55, 1.75, 6.1, 4.5)
    add_picture_fit(s, "adult_compare_fronts.png", 6.8, 1.75, 6.0, 4.5)
    add_text(s, 0.6, 6.35, 6.0, 0.35, [dict(t="COMPAS", size=13, bold=True, color=INDIGO, align=PP_ALIGN.CENTER, ltr=True)])
    add_text(s, 6.8, 6.35, 6.0, 0.35, [dict(t="Adult", size=13, bold=True, color=INDIGO, align=PP_ALIGN.CENTER, ltr=True)])
    add_footer(s, 15)

    # 16. References — complete bibliographic details and stable links
    s = new_slide(prs)
    add_title_bar(s, "منابع", 15)
    refs = [
        ("[1] García-Galindo, A., López-De-Castro, M., & Armañanzas, R. (2025). Fair prediction sets through multi-objective hyperparameter optimization. Machine Learning, 114, Article 27. https://doi.org/10.1007/s10994-024-06721-w", 1.35),
        ("[2] Romano, Y., Sesia, M., & Candès, E. J. (2020). Classification with valid and adaptive coverage. Advances in Neural Information Processing Systems, 33.", 2.55),
        ("[3] Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. Springer. https://doi.org/10.1007/b106715", 3.55),
        ("[4] Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. IEEE Transactions on Evolutionary Computation, 6(2), 182–197. https://doi.org/10.1109/4235.996017", 4.55),
        ("Code and corrected-split outputs: https://github.com/KimiaBahari/fair-conformal", 5.75),
    ]
    for text, yy in refs:
        add_box(s, 0.65, yy, 12.0, 0.88 if yy < 5.5 else 0.72, fill=LIGHT, line=ACCENT, radius=0.06)
        add_text(s, 0.9, yy + 0.08, 11.5, 0.72,
                 [dict(t=text, size=12 if yy < 5.5 else 13, color=INK, ltr=True, align=PP_ALIGN.LEFT)])
    add_footer(s, 16)

    # 17. Closing
    s = new_slide(prs)
    add_grad_box(s, 0, 0, 13.333, 7.5, DEEP, INDIGO, angle=0)
    add_grad_box(s, 0, 4.0, 13.333, 0.06, ACCENT, ACCENT2, angle=0)
    add_text(s, 1.5, 2.15, 10.3, 1.2,
             [dict(t="ممنون از توجه شما", size=40, bold=True, color=WHITE, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 4.3, 10.3, 1.8,
             [dict(t="کد و نتایج اصلاح‌شده: github.com/KimiaBahari/fair-conformal", size=15,
                   color=WHITE, align=PP_ALIGN.CENTER),
              dict(t="نتایج: results_splitfix/summary_final.txt · baseline_summary.csv", size=13,
                   color=PALE2, align=PP_ALIGN.CENTER, space_before=6, ltr=True)])

    prs.save(str(OUT))
    print("[saved]", OUT)


if __name__ == "__main__":
    build()
