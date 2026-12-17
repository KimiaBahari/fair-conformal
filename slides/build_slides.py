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
FIG = ROOT / "results" / "figs"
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

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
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
        text = _fix_bidi(ln["t"])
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
            txt = _fix_bidi(str(data[i][j]))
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

    # ---------------- 1. title ----------------
    s = new_slide(prs)
    add_grad_box(s, 0, 0, 13.333, 7.5, DEEP, INDIGO, angle=0)
    add_grad_box(s, 0, 4.62, 13.333, 0.06, ACCENT, ACCENT2, angle=0)
    add_text(s, 0.9, 0.95, 11.5, 1.5,
             [dict(t="بازتولید و بهبود «مجموعه‌های پیش‌بینی منصفانه از طریق بهینه‌سازی چندهدفهٔ ابرپارامتر»",
                   size=30, bold=True, color=WHITE, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 2.35, 10.3, 0.7,
             [dict(t="Fair Prediction Sets through Multi-Objective Hyperparameter Optimization",
                   size=17, color=PALE2, italic=True, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 3.2, 10.3, 1.2,
             [dict(t="García-Galindo · López-De-Castro · Armañanzas — Machine Learning 114:27 (2025)",
                   size=15, color=PALE, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 4.95, 10.3, 1.6,
             [dict(t="کیمیا بهاری", size=22, bold=True, color=WHITE,
                   align=PP_ALIGN.CENTER),
              dict(t="مبانی یادگیری آماری (شناسایی الگو) — استاد: دکتر محمدعلی تبرزد",
                   size=14, color=PALE, space_before=6, align=PP_ALIGN.CENTER),
              dict(t="github.com/KimiaBahari/fair-conformal", size=13,
                   color=PALE2, space_before=6, align=PP_ALIGN.CENTER, ltr=True)])

    # ---------------- 2. the problem ----------------
    s = new_slide(prs)
    add_title_bar(s, "مسئله در یک اسلاید", 1)
    add_text(s, 0.5, 1.12, 12.3, 0.9,
             [dict(t="پیش‌بینی هم‌نوا به‌جای یک برچسب، «مجموعه‌ای از برچسب‌ها» می‌دهد که با احتمال دست‌کم ۱ منهای آلفا، برچسب واقعی در آن است.",
                   size=18, bold=True, color=PURPLE)])
    add_box(s, 7.0, 2.0, 5.8, 1.75, fill=LIGHT, line=ACCENT, radius=0.12)
    add_text(s, 7.2, 2.12, 5.4, 1.55,
             [dict(t="کارایی: f1", size=18, bold=True, color=INDIGO),
              dict(t="میانگین اندازهٔ مجموعه‌های پیش‌بینی", size=15),
              dict(t="هدف: کمینه شود", size=13, color=MUTED)])
    add_box(s, 0.55, 2.0, 5.8, 1.75, fill=LIGHT, line=ACCENT, radius=0.12)
    add_text(s, 0.75, 2.12, 5.4, 1.55,
             [dict(t="انصاف: f2", size=18, bold=True, color=INDIGO),
              dict(t="درصدِ اختلاف پوشش گروه ممتاز با سایر گروه‌ها", size=15),
              dict(t="هدف: کمینه شود", size=13, color=MUTED)])
    add_text(s, 0.55, 3.95, 12.3, 1.0,
             [dict(t="این دو هدف با هم رقابت دارند: مجموعه‌های کوچک‌تر در برابر پوشش نابرابر بین گروه‌ها.",
                   size=19, bold=True, color=ACCENT)])
    add_text(s, 0.55, 4.7, 12.3, 1.8,
             [dict(t="ایدهٔ مقاله: ابرپارامترهای مدل را با NSGA-II جست‌وجو کن تا «جبههٔ پارتو» به دست بیاید:",
                   size=17),
              dict(t="طیفی از مدل‌ها، از «کم‌حجم و نابرابر» تا «حجیم و برابر» — یک منو، نه یک مدل.",
                   size=17, bold=True, color=ACCENT2),
              dict(t="کار من: پیاده‌سازی خط لوله و اجرای محدود؛ خطای تقسیم داده اصلاح و صریحاً گزارش شد.",
                   size=16, color=MUTED, space_before=8)])
    add_footer(s, 2)

    # ---------------- 3. pipeline ----------------
    s = new_slide(prs)
    add_title_bar(s, "خط لولهٔ روش (بازتولید)", 2)
    steps = [
        ("داده", "Adult و COMPAS\nتقسیم چینه‌ای روی برچسب و گروه"),
        ("تقسیم ۴۰/۱۰/۲۵/۲۵", "روش اصلاح‌شده؛ خطای اولیه افشا شد"),
        ("فرد NSGA-II", "بردار ژنی در d بعد، سپس decode() و ابرپارامترها"),
        ("ارزیابی", "برازش، کالیبراسیون split CP، ارزیابی (f1, f2) روی val"),
        ("جبههٔ پارتو", "برای هر seed؛ تعداد بسته به سلول ۳ تا ۱۰"),
    ]
    x = 12.75
    bw, bh, gap = 2.32, 2.3, 0.16
    for i, (t, d) in enumerate(steps):
        x -= bw
        c1, c2 = (PURPLE, DEEP) if i in (0, 4) else (INDIGO, BLUE)
        add_grad_box(s, x, 1.5, bw, bh, c1, c2, angle=0)
        add_text(s, x + 0.1, 1.62, bw - 0.2, 0.55,
                 [dict(t=t, size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER)])
        add_text(s, x + 0.1, 2.2, bw - 0.2, 1.5,
                 [dict(t=d, size=11.5, color=PALE, align=PP_ALIGN.CENTER)])
        if i < 4:
            add_text(s, x - gap - 0.1, 2.4, 0.3, 0.5,
                     [dict(t="‹", size=22, bold=True, color=ACCENT,
                           align=PP_ALIGN.CENTER, ltr=True)])
        x -= gap
    add_text(s, 0.5, 4.15, 12.3, 0.5,
             [dict(t="جزئیات کلیدی مقاله که پیاده شد", size=18, bold=True, color=PURPLE)])
    add_text(s, 0.5, 4.7, 12.3, 2.2,
             [dict(t="• توقف صبورانه: اگر ۱۰ نسل بهبود نباشد، الگوریتم تمام می‌شود", size=15),
              dict(t="• قید «مجموعهٔ کامل»: مجموعه‌ای که همهٔ کلاس‌ها را بپوشاند نامعتبر است؛ با نامساوی f1 ≤ K − 0.001 اعمال شد که K تعداد کلاس‌هاست", size=15),
              dict(t="• تنظیمات NSGA-II: ترکیب SBX با احتمال ۰٫۹ و eta برابر ۱۵؛ جهش چندجمله‌ای با eta برابر ۵؛ جمعیت ۲۰ و حداکثر ۱۵ نسل (به‌جای ۵۰ و ۲۰۰ — محدودیت منابع)", size=15),
              dict(t="• سقف داده‌محور درخت: عمق و تعداد برگ‌های یک درخت نامحدود روی proper-train", size=15)])
    add_footer(s, 3)

    # ---------------- 4. reproduction results ----------------
    s = new_slide(prs)
    add_title_bar(s, "بازتولید: اعتبار پوشش و جبهه‌ها", 3)
    add_text(s, 0.5, 1.1, 5.9, 0.45,
             [dict(t="جدول ۳ — پوشش تجربی روی آزمون، باید نزدیک به ۱−α باشد", size=15, bold=True, color=PURPLE)])
    data = [["دیتاست / مدل", "α=0.05", "α=0.10", "α=0.20"],
            ["Adult / logit", "0.952", "0.899", "0.800"],
            ["COMPAS / logit", "0.947", "0.891", "0.795"],
            ["COMPAS / tree (APS)", "0.954", "0.900", "0.797"]]
    table(s, 0.5, 1.62, 5.9, 2.1, data, col_widths=[2.3, 1.2, 1.2, 1.2], fs=13)
    add_text(s, 0.5, 3.85, 5.9, 1.05,
             [dict(t="پوشش نزدیک مقدار اسمی است؛ نتایج محدود و توصیفی‌اند.",
                   size=14, bold=True, color=GREEN),
              dict(t="الگوی جبهه‌ها روی والیدیشن:", size=14, bold=True, color=PURPLE, space_before=8)])
    data2 = [["جبهه", "f1", "f2"],
             ["COMPAS / logit", "1.507 تا 1.534", "از نمودار"],
             ["COMPAS / tree", "1.537 تا 1.605", "از نمودار"],
             ["Adult / logit", "1.866 تا 1.878", "از نمودار"]]
    table(s, 0.5, 5.0, 5.9, 1.7, data2, col_widths=[2.1, 2.1, 1.7], fs=12)
    add_picture_fit(s, "compas_compare_fronts.png", 6.6, 1.15, 6.3, 4.1)
    add_text(s, 6.6, 5.3, 6.3, 1.4,
             [dict(t="جبهه‌های میانگین COMPAS با تقسیم اصلاح‌شده؛ شکل، مصالحه را نشان می‌دهد نه برتری قطعی را.",
                   size=12.5, color=MUTED, align=PP_ALIGN.CENTER),
              dict(t="تفسیر نهایی باید با سنجه‌های هر دو هدف و تعداد seedها همراه باشد.", size=13,
                   bold=True, color=INDIGO, align=PP_ALIGN.CENTER, space_before=4)])
    add_footer(s, 4)

    # ---------------- 5. COMPAS fronts per classifier ----------------
    s = new_slide(prs)
    add_title_bar(s, "جبهه‌های COMPAS به تفکیک مدل", 4)
    add_picture_fit(s, "compas_logit_front.png", 0.4, 1.15, 6.2, 4.5)
    add_picture_fit(s, "compas_tree_front.png", 6.7, 1.15, 6.2, 4.5)
    add_text(s, 0.4, 5.75, 6.2, 1.1,
             [dict(t="logit: جبههٔ میانگین بر اساس ۱۰ seed؛ داده با تقسیم اصلاح‌شده.",
                   size=13, bold=True, color=INDIGO, align=PP_ALIGN.CENTER)])
    add_text(s, 6.7, 5.75, 6.2, 1.1,
             [dict(t="tree: جبهه با تقسیم اصلاح‌شده؛ از برتری قطعی نتیجه نمی‌گیریم.",
                   size=13, bold=True, color=INDIGO, align=PP_ALIGN.CENTER)])
    add_footer(s, 5)

    # ---------------- 6. Adult front ----------------
    s = new_slide(prs)
    add_title_bar(s, "جبههٔ Adult با logit و ۱۰ seed", 5)
    add_picture_fit(s, "adult_logit_front.png", 4.2, 1.15, 5.0, 4.3)
    add_text(s, 9.4, 1.4, 3.5, 4.4,
             [dict(t="چه می‌بینیم؟", size=17, bold=True, color=PURPLE),
              dict(t="• جبهه در بازهٔ کوچکی از f1 کشیده شده: 1.866 تا 1.878", size=14),
              dict(t="• میانگین f2 از 0.94٪ به 0.64٪ می‌رسد", size=14),
              dict(t="• یعنی روی Adult هم می‌شود «برابری پوشش» را با افزایش ناچیز اندازهٔ مجموعه خرید", size=14),
              dict(t="• ساختار ۳ کلاسه (۴۰/۳۶/۲۴ درصد) دلیل این جبههٔ جمع‌وجور است", size=14, color=MUTED)])
    add_text(s, 0.5, 5.65, 3.4, 1.3,
             [dict(t="۱۰ seed، والیدیشن، α=0.10", size=12.5, color=MUTED)])
    add_footer(s, 6)

    # ---------------- 7. baselines + significance ----------------
    s = new_slide(prs)
    add_title_bar(s, "محدودیت‌ها و اصلاح تقسیم داده", 6)
    add_text(s, 0.5, 1.15, 12.3, 0.55,
             [dict(t="در بازبینی نهایی، تقسیم داده اصلاح شد؛ خروجی‌های پیشین با تقسیم نادرست بودند.", size=16, color=MUTED)])
    data = [["موضوع", "گزارش درست"],
            ["تقسیم اصلاح‌شده", "40% آموزش · 10% کالیبراسیون · 25% اعتبارسنجی · 25% آزمون"],
            ["خروجی‌های results/", "قدیمی؛ برای نتیجه‌گیری استفاده نمی‌شوند"],
            ["خروجی‌های results_splitfix/", "منبع اعداد این نسخه"],
            ["استنباط آماری", "نتایج قبلی کنار گذاشته شد؛ بعضی سلول‌ها فقط 3 یا 5 seed دارند"],
            ["دامنه", "داده‌های نویسندگان؛ بدون Diabetes، Nursery و Random Forest"]]
    table(s, 0.5, 1.9, 12.3, 3.0, data, fs=13)
    add_text(s, 0.5, 5.1, 12.3, 1.45,
             [dict(t="این یک بازتولید آموزشیِ محدود است، نه بازتولید عددی کامل مقاله. نتایج توصیفی‌اند و نباید از آن‌ها برتری قطعی ادعا کرد.", size=17, bold=True, color=INDIGO)])
    add_footer(s, 7)

    # ---------------- 8. case study ----------------
    s = new_slide(prs)
    add_title_bar(s, "مطالعهٔ موردی — جدول 8 مقاله", 7)
    add_text(s, 0.5, 1.15, 12.3, 0.6,
             [dict(t="میانگین پنج seed؛ در هر seed انتخاب فقط با validation و بودجهٔ CP استاندارد انجام شد:",
                   size=17)])
    data = [["گروه", "پوشش آزمون", "اندازهٔ مجموعه"],
            ["مرد", "0.899", "1.709"],
            ["زن", "0.909", "1.534"],
            ["کل", "0.902", "1.651"]]
    table(s, 0.6, 1.95, 5.6, 2.4, data, fs=14, highlight={(1, 1), (2, 1)})
    add_text(s, 6.5, 1.95, 6.3, 2.6,
             [dict(t="چه می‌بینیم؟", size=17, bold=True, color=PURPLE),
              dict(t="• پوشش گروه‌ها نزدیک است (اختلاف حدود ۱ واحد درصد)", size=15),
              dict(t="• اندازهٔ مجموعه‌ها متفاوت است: ۱٫۷۱ در برابر ۱٫۵۳", size=15),
              dict(t="⟹ برابری پوشش به بهای نابرابری کارایی — دقیقاً پدیدهٔ مقاله", size=15,
                   bold=True, color=ACCENT)])
    add_text(s, 6.5, 4.6, 6.3, 1.6,
             [dict(t="ابرپارامترهای راه‌حل برگزیده:", size=15, bold=True, color=PURPLE),
              dict(t="بودجهٔ کارایی: CP استاندارد؛ انتخاب مستقل در هر seed",
                   size=13, color=MUTED, ltr=True)])
    add_text(s, 0.6, 4.75, 5.6, 1.6,
             [dict(t="مقاله (جدول ۸): 0.903/0.907؛ اندازه 1.733/1.544.", size=13),
              dict(t="حساسیت‌سنجی بدون قید بودجه: 0.903/0.908 و اندازه 1.739/1.561. پنج seed، نه ده.",
                   size=13, color=MUTED)])
    add_footer(s, 8)

    # ---------------- 9. improvements ----------------
    s = new_slide(prs)
    add_title_bar(s, "دو بهبود ما و آزمایش 2×4", 8)
    add_box(s, 6.95, 1.25, 5.9, 2.65, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 7.1, 1.35, 5.6, 2.45,
             [dict(t="۱) نمرهٔ APS به‌جای hinge", size=17, bold=True, color=INDIGO),
              dict(t="نمرهٔ تطبیقی: جمع احتمالات مرتب‌شده تا برچسب k، به‌همراه نویز تصادفی U", size=14),
              dict(t="• مقاله خودش به APS به‌عنوان کار آینده اشاره می‌کند", size=13),
              dict(t="• نسخهٔ تصادفی الزامی است: بدون نویز در COMPAS دوکلاسه اشباع می‌شود", size=13),
              dict(t="• پرچم score در کل خط لوله: مسئله، اجرا، فایل‌ها، تحلیل، شکل", size=13)])
    add_box(s, 0.55, 1.25, 5.9, 2.65, fill=LIGHT, line=ACCENT, radius=0.08)
    add_text(s, 0.7, 1.35, 5.6, 2.45,
             [dict(t="۲) تقویت گرادیان یا HistGradientBoosting", size=17, bold=True, color=INDIGO),
              dict(t="مدل چهارم با فضای ژنی ۶تایی:", size=14),
              dict(t="learning_rate · max_iter · max_leaf_nodes · max_depth · min_samples_leaf · l2_regularization",
                   size=12, ltr=True),
              dict(t="• قوی‌ترین خانوادهٔ مدل‌ها روی داده‌های جدولی", size=13, space_before=4),
              dict(t="• در اجرا، خطوط پایه، تحلیل و نمودارها ثبت شد", size=13)])
    add_text(s, 0.55, 4.15, 12.3, 1.1,
             [dict(t="آزمایش کامل 2×4: نمره‌های hinge و APS در برابر مدل‌های logit و tree و gb — جمعاً ۷۴ اجرای NSGA-II با seedهای هم‌شمار",
                   size=17, bold=True, color=ACCENT),
              dict(t="معیار مقایسه: Hypervolume جبهه‌ها (بزرگ‌تر بهتر) به‌همراه ویلکاکسون زوجی و فریدمن بین مدل‌ها",
                   size=15)])
    add_footer(s, 9)

    # ---------------- 10. HV table ----------------
    s = new_slide(prs)
    add_title_bar(s, "نتیجهٔ اصلی: جدول Hypervolume 2×4", 9)
    data = [["دیتاست", "logit hinge", "logit APS", "tree hinge", "tree APS", "gb hinge", "gb APS"],
            ["COMPAS", "0.840", "0.711", "0.924", "0.801", "0.995", "0.820"],
            ["Adult", "0.687", "0.590", "0.942", "0.926", "0.614", "1.003*"],
            ["شمار seed", "10/10", "5/5", "10/10", "5/5", "5/3", "5/3"]]
    table(s, 0.5, 1.3, 12.3, 2.35, data, fs=15, highlight={(1, 5), (2, 6)})
    add_text(s, 0.5, 3.85, 12.3, 2.7,
             [dict(t="نتایج تقسیم اصلاح‌شده؛ اعداد میانگین HV روی seedهای موجود.",
                   size=12.5, color=MUTED),
              dict(t="۱. COMPAS: میانگین gb/hinge=0.995؛ نتیجه توصیفی با پنج seed.", size=16, bold=True),
              dict(t="۲. Adult: tree/hinge=0.942 و gb/APS=1.003؛ هر دو برندهٔ متفاوت بسته به score هستند.", size=16, bold=True),
              dict(t="۳. تعداد seedها نامتوازن و کم است؛ آزمون‌های آماریِ مبتنی بر تقسیم قدیمی کنار گذاشته شدند.", size=16),
              dict(t="۴. تقسیم قدیمی خروجی داشت؛ گزارش نهایی از ۴۰/۱۰/۲۵/۲۵ استفاده می‌کند.", size=16, bold=True, color=GREEN)])
    add_footer(s, 10)

    # ---------------- 11. HV plots ----------------
    s = new_slide(prs)
    add_title_bar(s, "شکل‌های HV", 10)
    add_picture_fit(s, "hv_barplot_compas.png", 0.4, 1.3, 6.2, 4.1)
    add_picture_fit(s, "hv_barplot_adult.png", 6.7, 1.3, 6.2, 4.1)
    add_text(s, 0.4, 5.55, 6.2, 1.1,
             [dict(t="COMPAS: gb/hinge میانگین 0.995؛ توصیفی با ۵ seed.", size=14, bold=True, color=INDIGO, align=PP_ALIGN.CENTER)])
    add_text(s, 6.7, 5.55, 6.2, 1.1,
             [dict(t="Adult: tree/hinge=0.942؛ gb/APS=1.003.", size=14, bold=True, color=INDIGO, align=PP_ALIGN.CENTER)])
    add_footer(s, 11)

    # ---------------- 12. answers ----------------
    s = new_slide(prs)
    add_title_bar(s, "پاسخ به پرسش‌های پژوهش", 11)
    cards = [
        ("APS بهتر است؟",
         "با دادهٔ اصلاح‌شده هنوز برتری آماری APS/hinge ادعا نمی‌کنیم.\nنتیجه‌ها توصیفی‌اند و به تعداد seed محدودند.\n⟹ دربارهٔ تعمیم نتیجه محتاط باشیم.",
         INDIGO),
        ("GB برنده است؟",
         "COMPAS و Adult نتایج وابسته به dataset/score دارند.\nGB/hinge روی COMPAS بالاترین میانگین را دارد؛ GB/APS در Adult بالاترین است.\n⟹ شواهد توصیفی، نه قطعی.",
         ACCENT),
        ("بازتولید موفق بود؟",
         "خط لوله پیاده‌سازی شد؛ دامنهٔ اجرا محدود بود.\nخطای تقسیم اصلاح و نتایج قبلی کنار گذاشته شد.\nاین بازتولید محدود است، نه کامل.",
         GREEN),
    ]
    x = 9.05
    for title, body, colr in cards:
        add_box(s, x, 1.5, 4.0, 4.6, fill=LIGHT, line=colr, radius=0.07)
        add_text(s, x + 0.25, 1.7, 3.5, 0.6,
                 [dict(t=title, size=19, bold=True, color=colr, align=PP_ALIGN.CENTER)])
        add_text(s, x + 0.25, 2.45, 3.5, 3.5,
                 [dict(t=body, size=14.5, color=INK)])
        x -= 4.3
    add_text(s, 0.5, 6.3, 12.3, 0.6,
             [dict(t="جمع‌بندی: ارزش چارچوب مقاله در «طیف مصالحه» است؛ هر دو افزودهٔ ما این طیف را از دو زاویهٔ جدید بررسی کردند؛ نتیجه‌ها توصیفی‌اند.",
                   size=15.5, bold=True, color=PURPLE, align=PP_ALIGN.CENTER)])
    add_footer(s, 12)

    # ---------------- 13. limitations ----------------
    s = new_slide(prs)
    add_title_bar(s, "محدودیت‌ها و کارهای آینده", 12)
    add_text(s, 0.5, 1.2, 6.0, 0.5,
             [dict(t="محدودیت‌ها (صادقانه)", size=19, bold=True, color=PURPLE)])
    add_text(s, 0.5, 1.85, 6.0, 4.5,
             [dict(t="• بودجهٔ تکاملی: جمعیت ۲۰ و ۱۵ نسل (مقاله: ۵۰ و ۲۰۰)", size=15),
              dict(t="• شمار seedها: ۱۰ برای hinge در logit و tree؛ ۳ تا ۵ برای APS و gb", size=15),
              dict(t="• آزمون‌های معناداری مبتنی بر تقسیم قدیمی کنار گذاشته شدند؛ برخی سلول‌ها ۳ یا ۵ seed دارند", size=15),
              dict(t="• اجرا نشده: Diabetes و Nursery و RF", size=15),
              dict(t="• جزئیات پیاده‌سازی: pymoo به‌جای NSGA-II اختصاصی؛ کدگذاری لگاریتمی بعضی ژن‌ها", size=15),
              dict(t="• نتایج قبلی results/ با تقسیم نادرست ساخته شدند؛ results_splitfix منبع اعداد اصلاح‌شده است", size=15)])
    add_text(s, 6.9, 1.2, 6.0, 0.5,
             [dict(t="قدم بعدی", size=19, bold=True, color=GREEN)])
    add_text(s, 6.9, 1.85, 6.0, 4.5,
             [dict(t="• اجرای کامل با جمعیت ۵۰ و ۲۰۰ نسل روی همهٔ دیتاست‌های مقاله", size=15),
              dict(t="• فعال‌کردن RF (کد آماده است)", size=15),
              dict(t="• نمره‌های دیگر مثل RAPS و معیارهای انصاف دیگر (مثلاً برابر بودن اندازه)", size=15),
              dict(t="• ارزیابی روی داده‌های واقعی بیرون از این سه دیتاست", size=15),
              dict(t="• تبدیل گزارش به فرمت مقاله کنفرانسی (گام ۴ و ۵ راهنمای درس)", size=15)])
    add_footer(s, 13)

    # ---------------- 14. thanks ----------------
    s = new_slide(prs)
    add_grad_box(s, 0, 0, 13.333, 7.5, DEEP, INDIGO, angle=0)
    add_grad_box(s, 0, 4.0, 13.333, 0.06, ACCENT, ACCENT2, angle=0)
    add_text(s, 1.5, 2.3, 10.3, 1.2,
             [dict(t="ممنون از توجه شما", size=40, bold=True, color=WHITE, align=PP_ALIGN.CENTER)])
    add_text(s, 1.5, 4.3, 10.3, 1.8,
             [dict(t="کد و بازتولید: github.com/KimiaBahari/fair-conformal", size=16,
                   color=WHITE, align=PP_ALIGN.CENTER),
              dict(t="همهٔ جدول‌ها: results_splitfix/summary_final.txt", size=14,
                   color=PALE2, align=PP_ALIGN.CENTER, space_before=6)])

    prs.save(str(OUT))
    print("[saved]", OUT)


if __name__ == "__main__":
    build()
