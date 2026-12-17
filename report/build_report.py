# -*- coding: utf-8 -*-
"""
Build the Persian course report (Word .docx) for the fair-conformal project.

Usage:  python report/build_report.py
Output: report/گزارش_پروژه_تشخیص_مجموعه‌های_منصفانه.docx
"""
from __future__ import annotations

import os
from pathlib import Path

import docx
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "results" / "figs"
OUT = Path(__file__).resolve().parent / "fair_conformal_report.docx"

FONT_FA = "B Nazanin"      # classic Persian serif; falls back to Word default if absent
FONT_FA_ALT = "Tahoma"
FONT_EN = "Calibri"

BODY = 12          # pt
H1 = 16
H2 = 14
TITLE = 24

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def set_rtl(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    pPr.append(bidi)
    return paragraph


def style_run(run, size=BODY, bold=False, italic=False, color=None,
              font=FONT_FA, rtl=True):
    r = run._r
    rPr = r.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:cs"), font)
    rFonts.set(qn("w:ascii"), FONT_EN)
    rFonts.set(qn("w:hAnsi"), FONT_EN)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rPr.append(sz)
    szCs = OxmlElement("w:szCs"); szCs.set(qn("w:val"), str(int(size * 2))); rPr.append(szCs)
    if rtl:
        rt = OxmlElement("w:rtl"); rPr.append(rt)
    return run


def para(doc, text, size=BODY, bold=False, italic=False, align="justify",
         space_after=6, first_indent=0.6, rtl=True, color=None, keep_with_next=False):
    p = doc.add_paragraph()
    if rtl:
        set_rtl(p)
    amap = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT, "left": WD_ALIGN_PARAGRAPH.LEFT}
    p.alignment = amap[align]
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.25
    if first_indent and align == "justify":
        # indent from the right for RTL
        pPr = p._p.get_or_add_pPr()
        ind = OxmlElement("w:ind"); ind.set(qn("w:firstLine"), str(int(first_indent * 567)))
        pPr.append(ind)
    if keep_with_next:
        pf.keep_with_next = True
    run = p.add_run(text)
    style_run(run, size=size, bold=bold, italic=italic, rtl=rtl, color=color)
    return p


def rich(doc, parts, size=BODY, align="justify", space_after=6,
         first_indent=0.6):
    """parts = list of (text, bold, italic[, latin]) tuples."""
    p = doc.add_paragraph()
    set_rtl(p)
    amap = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT, "left": WD_ALIGN_PARAGRAPH.LEFT}
    p.alignment = amap[align]
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    if first_indent and align == "justify":
        pPr = p._p.get_or_add_pPr()
        ind = OxmlElement("w:ind"); ind.set(qn("w:firstLine"), str(int(first_indent * 567)))
        pPr.append(ind)
    for part in parts:
        text, b, i = part[0], part[1], part[2]
        latin = part[3] if len(part) > 3 else False
        run = p.add_run(text)
        style_run(run, size=size, bold=b, italic=i, rtl=not latin)
    return p


def h1(doc, text, num=None):
    p = doc.add_paragraph()
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    if num:
        run = p.add_run(f"{num}. ")
        style_run(run, size=H1, bold=True, color=(0x1F, 0x3B, 0x73))
    run = p.add_run(text)
    style_run(run, size=H1, bold=True, color=(0x1F, 0x3B, 0x73))
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    style_run(run, size=H2, bold=True, color=(0x2E, 0x5A, 0x9E))
    return p


def bullet(doc, text, size=BODY):
    p = doc.add_paragraph(style="List Paragraph")
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    pPr = p._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi"); pPr.append(bidi)
    ind = OxmlElement("w:ind"); ind.set(qn("w:right"), "340"); ind.set(qn("w:hanging"), "280")
    pPr.append(ind)
    run = p.add_run("• " + text)
    style_run(run, size=size)
    return p


def caption(doc, text, before=True):
    p = doc.add_paragraph()
    set_rtl(p)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2 if not before else 4)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run(text)
    style_run(run, size=9.5, italic=True, color=(0x44, 0x44, 0x44))
    return p


def add_figure(doc, filename, cap, width_cm=13.5):
    fp = FIG / filename
    if not fp.exists():
        para(doc, f"[figure missing: {filename}]", align="center")
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(fp), width=Cm(width_cm))
    caption(doc, cap)


def make_table(doc, rows, widths=None, header_bold=True, font_size=9.5,
               align_first_right=True):
    """rows: list of lists of str. First row = header."""
    n_cols = len(rows[0])
    t = doc.add_table(rows=len(rows), cols=n_cols)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER

    # set RTL table: <w:bidiVisual/>
    tbl = t._tbl
    tblPr = tbl.tblPr
    bidi = OxmlElement("w:bidiVisual")
    tblPr.append(bidi)

    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_rtl(p)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            txt = str(val)
            star = txt.endswith("*")
            if star:
                txt = txt[:-1]
            is_num = any(ch.isdigit() for ch in txt) and not txt.strip().startswith("**")
            run = p.add_run(txt)
            style_run(run, size=font_size,
                      bold=bool(star) or (i == 0 and header_bold),
                      rtl=not is_num)
            if i == 0:
                # light header shading
                tcPr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "DCE6F1")
                tcPr.append(shd)
    if widths:
        for j, w in enumerate(widths):
            for i in range(len(rows)):
                t.cell(i, j).width = Cm(w)
    return t


def spacer(doc, pts=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(pts)
    return p


def page_break(doc):
    doc.add_page_break()


def setup_document():
    d = docx.Document()
    # page: A4 + margins
    sec = d.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)

    # default font for Normal style
    st = d.styles["Normal"]
    st.font.name = FONT_EN
    st.font.size = Pt(BODY)
    rpr = st.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:cs"), FONT_FA)
    rfonts.set(qn("w:ascii"), FONT_EN)
    rfonts.set(qn("w:hAnsi"), FONT_EN)

    # document defaults: bidi
    return d


# --------------------------------------------------------------------------
# CONTENT
# --------------------------------------------------------------------------
def cover(doc):
    para(doc, "به نام خدا", size=14, bold=True, align="center", first_indent=0, space_after=18)
    para(doc, "گزارش پروژهٔ درسی", size=14, bold=True, align="center", rtl=False, space_after=4)
    para(doc, "بازتولید و بهبود «مجموعه‌های پیش‌بینی منصفانه از طریق بهینه‌سازی چندهدفهٔ ابرپارامتر»",
         size=TITLE, bold=True, align="center", first_indent=0, space_after=10)
    para(doc, "Fair Prediction Sets through Multi-Objective Hyperparameter Optimization",
         size=13, bold=False, italic=True, align="center", rtl=False, first_indent=0,
         color=(0x2E, 0x5A, 0x9E), space_after=24)

    para(doc, "مقالهٔ پایه:", size=12, bold=True, align="center", first_indent=0, space_after=2)
    para(doc, "García-Galindo, López-De-Castro, Armañanzas (2025) — Machine Learning 114:27",
         size=11, align="center", rtl=False, first_indent=0, space_after=30)

    para(doc, "نگارش: کیمیا بهاری", size=13, bold=True, align="center", first_indent=0, space_after=6)
    para(doc, "درس: مبانی یادگیری آماری (شناسایی الگو)", size=12, align="center", first_indent=0, space_after=4)
    para(doc, "استاد: دکتر محمدعلی تبرزد", size=12, align="center", first_indent=0, space_after=4)
    para(doc, "دانشگاه / نیمسال: دانشگاه آزاد اسلامی واحد شیراز / نیمسال اول ۱۴۰۵", size=12, align="center",
         first_indent=0, space_after=30)
    para(doc, "مخزن کد: github.com/KimiaBahari/fair-conformal", size=10.5,
         align="center", rtl=False, first_indent=0,
         color=(0x55, 0x55, 0x55), space_after=2)
    para(doc, "تاریخ: آذر ۱۴۰۵ (دسامبر ۲۰۲۶)", size=10.5, align="center",
         first_indent=0, color=(0x55, 0x55, 0x55))
    page_break(doc)


def abstract(doc):
    h1(doc, "چکیده")
    para(doc, "این گزارش بازتولید محدود و سپس بهبود مقالهٔ «مجموعه‌های پیش‌بینی منصفانه از طریق بهینه‌سازی چندهدفهٔ ابرپارامتر» (گارسیا-گالیندو و همکاران، ۲۰۲۵) را شرح می‌دهد. روش، پیش‌بینی هم‌نوا را با NSGA-II ترکیب می‌کند تا اندازهٔ مجموعه و شکاف پوشش گروه‌ها را هم‌زمان بهینه کند. پس از بازبینی، خطای تقسیم داده کشف و اصلاح شد: تقسیم درست ۴۰/۱۰/۲۵/۲۵ است؛ نتایج قبلیِ پوشهٔ results/ با تقسیم نادرست تولید شده بودند و در این گزارش مبنای نتیجه‌گیری نیستند. جست‌وجوی اصلاح‌شده با بودجهٔ کمتر از مقاله انجام شد؛ دیتاست‌های اجراشده Adult و COMPAS هستند و تعداد seedها بسته به سلول ۳، ۵ یا ۱۰ است. بهبودها شامل جایگزینی hinge با APS و افزودن HistGradientBoosting است. نتایج پوشش به مقدار اسمی نزدیک‌اند و میانگین HV روی COMPAS به نفع GB/hinge است؛ اما به‌علت تعداد seed محدود، این یافته‌ها توصیفی‌اند، نه اثبات برتری آماری. مطالعهٔ موردی Adult/tree از انتخاب مستقل در هر seed، فقط بر پایهٔ validation، استفاده می‌کند. این گزارش صریحاً محدودیت‌ها را ثبت می‌کند و ادعای بازتولید عددی کامل ندارد.", size=11.5)
    page_break(doc)


def section_intro(doc):
    h1(doc, "مقدمه و انگیزه", num=1)

    h2(doc, "۱٫۱ پیش‌بینی مجموعه‌ای و هم‌نوایی")
    para(doc, "پیش‌بینی هم‌نوا (conformal prediction) چارچوبی بدون فرضِ توزیعی است که از هر طبقه‌بند "
              "دلخواهی، «مجموعه‌های پیش‌بینی» با تضمین پوشش می‌سازد: به‌جای یک برچسب، فهرستی از برچسب‌ها "
              "برمی‌گرداند که با احتمال بالا (دست‌کم 1−α) برچسب واقعی در آن است. روش استاندارد «تقسیم» "
              "شده (split CP) کار ساده‌ای دارد: بخشی از داده برای آموزش مدل، بخشی برای «کالیبراسیون» و "
              "بخشی برای آزمون. بر پایهٔ نمرات عدم‌انطباق کالیبراسیون، آستانه‌ای (چندک) محاسبه می‌شود و "
              "هر برچسبی که امتیازش از آن کمتر باشد در مجموعه می‌ماند. تضمین پوشش حاشیه‌ای است: "
              "P(Y ∈ C(X)) ≥ 1−α، صرف‌نظر از توزیع داده.") 

    h2(doc, "۱٫۲ انصاف: پوشش برابر")
    para(doc, "تضمین حاشیه‌ای دربارهٔ گروه‌ها حرفی نمی‌زند: ممکن است مجموعه‌ها برای یک گروه نژادی یا جنسیتی "
              "بزرگ‌تر و برای گروه دیگر کوچک‌تر باشند (نابرابری در کارایی) یا نرخ پوشش دو گروه متفاوت "
              "باشد (نابرابری در اعتبار). مقالهٔ پایه روی «برابر بودن پوشش بین گروه‌ها» تمرکز می‌کند و "
              "آن را با معیار زیر می‌سنجد:")
    rich(doc, [("f2 = 100 × میانگین |Cov", False, True),
               ("privileged", True, False),
               (" − Cov", False, True),
               ("other", True, False),
               ("|", False, True)], align="center", first_indent=0)
    para(doc, "که در آن پوشش هر گروه، نسبت قرارگرفتن برچسب واقعیِ اعضای آن گروه در مجموعهٔ پیش‌بینی است. "
              "و «کارایی» با f1 = میانگین اندازهٔ مجموعه‌ها سنجیده می‌شود. بنابراین مسئله دو هدف رقیب "
              "دارد: کوچک‌تر کردن مجموعه‌ها (f1) و کوچک‌تر کردن شکاف (f2).")

    h2(doc, "۱٫۳ ایدهٔ مقالهٔ پایه")
    para(doc, "مقالهٔ گارسیا-گالیندو و همکاران (۲۰۲۵) نشان می‌دهد ابرپارامترهای طبقه‌بند به‌طور مستقیم بر "
              "این دو هدف اثر می‌گذارند و می‌توان آن‌ها را با یک الگوریتم بهینه‌سازی چندهدفهٔ "
              "تکاملی (NSGA-II) جست‌وجو کرد. خروجی الگوریتم یک «جبههٔ پارتو» از طبقه‌بندهای هم‌نواست: "
              "طیفی از مصالحه‌ها از «کم‌حجم و نابرابر» تا «حجیم و برابر». کاربر می‌تواند از این جبهه، "
              "مدل دلخواه خود را انتخاب کند. از دید مقاله، این طیف — نه یک مدل واحد — مزیت اصلی است. "
              "اما یک شکاف مهم در مقاله وجود دارد: تمام آزمایش‌ها فقط با نمرهٔ عدم‌انطباق hinge (یا "
              "LAC: 1 − p̂(x)_y) انجام شده‌اند و خودِ نویسندگان در بخش نتیجه‌گیری به نمرهٔ تطبیقی APS و "
              "مدل‌های دیگر به‌عنوان کار آینده اشاره می‌کنند.")

    h2(doc, "۱٫۴ کار ما")
    para(doc, "هدف این پروژه دو چیز است: (۱) بازتولید دقیق روش مقاله از صفر — از جمله تقسیم داده و "
              "مراحل NSGA-II، دو هدف، قید مجموعهٔ کامل، توقف صبورانه، جدول‌های مقاله و مطالعهٔ موردی — "
              "و (۲) پیشنهاد و ارزیابی دو بهبود: نمرهٔ APS و طبقه‌بند تقویت گرادیان، همراه با مقایسهٔ "
              "کمّی همهٔ ترکیب‌ها با حجم بیشینه (HV) و آزمون‌های آماری. پرسش‌های پژوهش:")
    bullet(doc, "آیا نمرهٔ تطبیقی APS جبههٔ بهتری (نسبت به hinge) می‌سازد؟")
    bullet(doc, "آیا مدل تقویت گرادیان (gb) در این بازی چندهدفه از logit و tree بهتر عمل می‌کند؟")
    bullet(doc, "آیا نتایج با کیفیت پیش‌بینی‌شدهٔ مقاله همخوان هستند؟")


def section_background(doc):
    h1(doc, "پیش‌زمینه", num=2)

    h2(doc, "۲٫۱ پیش‌بینی هم‌نوا با تقسیم (Split Conformal Prediction)")
    para(doc, "داده به چهار بخش تقسیم می‌شود: proper-train (آموزش مدل)، کالیبراسیون (محاسبهٔ نمرات)، "
              "والیدیشن (ارزیابی در طول بهینه‌سازی)، و آزمون (ارزیابی نهایی). برای هر نمونهٔ کالیبراسیون "
              "و هر برچسب k، نمرهٔ عدم‌انطباق s(x, k) حساب می‌شود (مثلاً s = 1 − p̂(x)_k). سپس:")
    rich(doc, [("q = ⌈(n+1)(1−α)⌉-اُمین مقدار مرتب‌شده از نمرات", False, True)], align="center", first_indent=0)
    para(doc, "و مجموعهٔ پیش‌بینی چنین است: C(x) = { k : s(x, k) ≤ q }. اگر از «p-value»ِ "
              "p(x,k) = |{i: s_i > s(x,k)}| / (n+1) استفاده کنیم، برچسب با p > α در مجموعه می‌ماند "
              "— این همان صورت‌بندی مقاله است. نتیجه: 1−α ≤ P(Y ∈ C(X)) ≤ 1−α + 1/(n+1).")

    h2(doc, "۲٫۲ نمره‌های عدم‌انطباق")
    para(doc, "نمرهٔ hinge (که مقاله استفاده می‌کند) برای هر برچسب فقط از احتمالِ همان برچسب استفاده "
              "می‌کند: s(x,k) = 1 − p̂(x)_k. نمرهٔ APS (Adaptive Prediction Sets، رومانو و همکاران ۲۰۲۰) "
              "اطلاعات کل توزیع را به‌کار می‌گیرد: برچسب‌ها را به ترتیب نزولی احتمال مرتب می‌کند و "
              "احتمالات را تا رسیدن به برچسب k جمع می‌زند (به‌علاوهٔ یک نویز تصادفی U ~ Uniform(0,1) "
              "ضرب در احتمال برچسب k؛ نسخهٔ تصادفی برای تضمین دقیق پوشش). APS برای نمونه‌های سخت "
              "(کم‌اطمینان)، مجموعه‌های بزرگ‌تر و برای نمونه‌های راحت مجموعه‌های کوچک‌تر می‌سازد — "
              "یعنی اندازهٔ مجموعه «تطبیقی» است، برخلاف hinge که برای هر نمونه آستانهٔ ثابت دارد.")

    h2(doc, "۲٫۳ بهینه‌سازی چندهدفه و NSGA-II")
    para(doc, "در مسئلهٔ ما هر «فرد» یک بردار ژنی x ∈ [0,1]^d است که با تابع decode به ابرپارامترهای "
              "واقعی مدل ترجمه می‌شود. تابع هدف دوگانه (f1, f2) است که روی والیدیشن ارزیابی می‌شود. "
              "NSGA-II (دب و همکاران ۲۰۰۲) جمعیتی از راه‌حل‌ها را با دو مکانیسم پیش می‌برد: "
              "مرتب‌سازی نامغلوب (نردبان پارتو) و فاصلهٔ ازدحام (تنوع)، به‌همراه انتخاب تورنمنتی "
              "دودویی، ترکیب SBX (احتمال ۰٫۹) و جهش چندجمله‌ای (μ=5). خروجی، مجموعهٔ جبههٔ پارتو است: "
              "راه‌حل‌هایی که هیچ‌کدام در هر دو هدف بر دیگری برتری ندارند.")

    h2(doc, "۲٫۴ حجم بیشینه (Hypervolume)؛ معیار مقایسهٔ جبهه‌ها")
    para(doc, "برای مقایسهٔ دو جبهه نمی‌توان فقط به نمودار چشم دوخت. حجم بیشینه، مساحت ناحیه‌ای است "
              "که جبهه و یک «نقطهٔ مرجع» مرزی می‌بندند: هرچه HV بزرگ‌تر، جبهه بهتر. ما هر دو هدف را "
              "با کران‌های سراسری نرمال کردیم (f1 از کمینه تا K، تعداد کلاس‌ها؛ f2 از ۰ تا بیشینه) و "
              "نقطهٔ مرجع را (1.05, 1.05) گرفتیم. سپس HV را برای هر اجرا حساب کردیم، میانگین و انحراف "
              "معیار روی seedها گزارش شد و برای مقایسه‌ها از آزمون‌های ویلکاکسون (زوجی روی seed) و "
              "فریدمن (بین مدل‌ها) استفاده شد.")


def section_method(doc):
    h1(doc, "روش مقالهٔ پایه و جزئیات پیاده‌سازی", num=3)

    h2(doc, "۳٫۱ پروتکل داده و تقسیم")
    para(doc, "دیتاست‌های مقاله: Adult (طبقه‌بندی درآمد، ۳ کلاس، گروه حساس جنسیت)، COMPAS (بازگشت مجدد "
              "دو ساله، ۲ کلاس، نژاد)، Diabetes (بازگشت به بیمارستان، ۳ کلاس، ۶ گروه نژادی)، Nursery "
              "(۴ کلاس، وضعیت مالی). در این پروژه — به‌دلیل محدودیت منابع محاسباتی — دو دیتاست Adult "
              "و COMPAS به‌طور کامل اجرا شدند (Diabetes با ۱۰۱٬۷۶۶ رکورد تنها در حد داده‌آماده‌سازی "
              "بازبینی شد). پروتکل تقسیم دقیقاً مطابق مقاله است: ابتدا ۲۵٪ داده به‌عنوان آزمون جدا "
              "می‌شود؛ از ۷۵٪ باقی‌مانده ۲۵٪ برای (train+cal) و ۷۵٪ برای اعتبارسنجی (val)؛ سپس از "
              "train+cal، ۲۰٪ برای کالیبراسیون و ۸۰٪ برای proper-train برداشته می‌شود. همهٔ تقسیم‌ها "
              "«چینه‌ای» روی زوج (برچسب، ویژگی حساس) هستند تا نسبت کلاس‌ها و گروه‌ها حفظ شود. اندازهٔ "
              "نهایی برای COMPAS (seed=1): proper-train ۳۲۴۵، کالیبراسیون ۸۱۲، val ۱۳۵۳، آزمون ۱۸۰۴. "
              "گروه «ممتاز» در هر دیتاست، گروه اکثریت است (مرد در Adult، سفیدپوست در COMPAS).")

    h2(doc, "۳٫۲ فضای جست‌وجوی ابرپارامترها")
    para(doc, "جدول ۲ مقاله، بازهٔ هر ژن را تعیین می‌کند. ما همان بازه‌ها را در [0,1] کدگذاری کردیم "
              "(خطی، لگاریتمی برای بازه‌های چند مرتبه‌ای، یا انتخابی برای criterion). جدول ۱ خلاصهٔ "
              "فضای جست‌وجو در پیاده‌سازی ماست.")
    make_table(doc, [
        ["مدل", "ژن‌ها (بازه)", "تعداد"],
        ["logit", "max_iter [20,200] · tol [1e-3,0.1] · C [1e-2,1e5] · l1_ratio [0,1]", "4"],
        ["tree", "criterion {gini,entropy} · max_depth [2, cap] · min_samples_split [2, 10%|train|] · max_leaf_nodes [2, cap]", "4"],
        ["gb (افزودهٔ ما)", "learning_rate [0.01,0.5] · max_iter [20,300] · max_leaf_nodes [4,64] · max_depth [2,12] · min_samples_leaf [10,200] · l2_regularization [0,10]", "6"],
        ["rf (کامل نشد)", "n_estimators [10,300] · max_features [0.1,1] · max_samples [0.1,1] · criterion · max_depth · min_samples_split · max_leaf_nodes", "7"],
    ], widths=[1.8, 12.2, 1.2])
    caption(doc, "جدول ۱: فضای جست‌وجوی ژن‌ها — بازتولید جدول ۲ مقاله + ردیف gb (افزودهٔ این پروژه).")
    para(doc, "دو سقف داده‌محورِ cap (مطابق بخش ۴٫۲ مقاله) با برازش یک درخت نامحدود روی proper-train "
              "به‌دست می‌آید: عمق و تعداد برگ‌های همان درخت (برای tree) و میانگین همین‌ها در یک "
              "جنگل ۳۰۰ درختی نامحدود (برای rf). جزئیات مدل‌ها: logit با حل‌گر saga و جریمهٔ elasticnet؛ "
              "درخت با min_samples_split محدود به ۱۰٪ اندازهٔ دادهٔ آموزش؛ gb برابر "
              "HistGradientBoostingClassifier از scikit-learn (نسخهٔ هیستوگرامی، سریع‌تر از "
              "GradientBoosting روی داده‌های بزرگ).")

    h2(doc, "۳٫۳ الگوریتم NSGA-II و توقف")
    para(doc, "هر فرد، پس از decode، روی proper-train برازش می‌شود، روی کالیبراسیون کالیبره می‌شود و "
              "مجموعه‌های پیش‌بینی روی val ساخته و دو هدف f1، f2 محاسبه می‌شوند. دو جزئیات کلیدی مقاله "
              "که ما هم پیاده کردیم: (۱) قید «مجموعهٔ کامل» برای مجموعه‌هایی که همهٔ کلاس‌ها را دربر "
              "می‌گیرند — در پیاده‌سازی مقاله به جای قید، f2 این راه‌حل‌ها ۱۰۰ گذاشته می‌شود؛ ما آن را "
              "به‌صورت قید نامساوی f1 − (K−1e-3) ≤ 0 پیاده کردیم. (۲) توقف صبورانه: اگر تا ۱۰ نسل "
              "بهبودی در جبهه نباشد، ادامه متوقف می‌شود. تنظیمات NSGA-II ما: جمعیت ۲۰، حداکثر ۱۵ نسل، "
              "SBX با احتمال ۰٫۹ و eta=15 (پیش‌فرض pymoo)، جهش چندجمله‌ای با eta=5. مقاله ۵۰/۲۰۰ "
              "گزارش می‌کند که به‌دلیل زمان اجرا کاهش داده شد (بخش ۶).")

    h2(doc, "۳٫۴ سنجه‌های ارزیابی و جدول‌های مقاله")
    para(doc, "مطابق مقاله: جدول ۳ نرخ پوشش حاشیه‌ای در سه سطح α ∈ {0.05, 0.10, 0.20}؛ جدول‌های ۴–۷ "
              "چکیدهٔ «درصدی» جبهه‌ها: به‌جای یک راه‌حل، پنج چکیده با چندک‌های جفت‌شدهٔ f1 و f2 "
              "گزارش می‌شود: min (کمترن f1)، Q1، Q2، Q3، max (بیشترین f1)؛ در هر نقطه چندکِ f1 با "
              "چندک مکمل f2 جفت می‌شود تا دو هدف همزمان و در امتداد جبهه گزارش شوند. جدول ۸ مطالعهٔ "
              "موردی «منصفانه‌ترین راه‌حل درخت در Adult» است. برای مقایسهٔ آماری، روش مقاله (فریدمن "
              "+ نمنیی، سطح ۵٪) پیاده شد: برای هر ردیفِ جدول‌های ۴–۷، تفاوت رتبه‌ها بین «جبهه»، "
              "«CP استاندارد با ابرپارامترهای پیش‌فرض» و «CP Mondrian» آزمون می‌شود (۳ گروه؛ توزیع ۲۰ "
              "راه‌حل جبهه هر بار به‌صورت یک گروه در برابر دو خط پایه).")

    h2(doc, "۳٫۵ دو بهبود پیشنهادی")
    para(doc, "بهبود اول — نمرهٔ APS: تابع aps_scores(proba) با نسخهٔ تصادفی APS (نویز U ~ U(0,1) با "
              "seed ثابت) پیاده شد و aps_cp مشابه standard_cp ساخته شد. دلیل انتخاب نسخهٔ تصادفی: در "
              "مسئلهٔ دوکلاسهٔ COMPAS، APS بدون نویز به مجموعهٔ همیشه-کامل میل می‌کند (تجمیع احتمالات "
              "به ۱ می‌رسد و هیچ آستانه‌ای مفید نیست)؛ این نکته را در آزمایش‌های اولیه دیدیم و گزارش "
              "کردیم. در کل مسیر کد، پارامتر --score (hinge/aps) اضافه شد: مسئله، اجرا، نام فایل‌ها، "
              "تحلیل و نمودارها همه از آن تبعیت می‌کنند.")
    para(doc, "بهبود دوم — طبقه‌بند تقویت گرادیان: مدل gb با فضای ژنی ۶تایی (جدول ۱) اضافه شد و در "
              "همهٔ اسکریپت‌ها (اجرا، خطوط پایه، تحلیل، نمودار) به‌عنوان مدل چهارم ثبت شد. دلیل "
              "انتخاب: GB در داده‌های جدولی قوی‌ترین خانوادهٔ مدل‌هاست و مرجع‌های معاصر در همین دیتاست‌ها "
              "بهتر عمل می‌کنند؛ سؤال این بود که «آیا جبههٔ پارتوی آن روی این مسئلهٔ دومدلی، جبهه‌های "
              "logit و tree را در HV شکست می‌دهد؟»")


def section_implementation(doc):
    h1(doc, "پیاده‌سازی", num=4)
    para(doc, "کل پروژه از صفر و در پایتون نوشته شد و در GitHub منتشر شده است. معماری ماژولی: ")
    make_table(doc, [
        ["ماژول", "وظیفه"],
        ["src/data.py", "بارگذاری ۳ دیتاست تمیز، برچسب/ویژگی حساس، تقسیم ۴۰/۱۰/۲۵/۲۵ چینه‌ای (پس از اصلاح خطای تقسیم)، اندازه‌ها"],
        ["src/conformal.py", "نمره‌های hinge، CP استاندارد، CP Mondrian، APS (تصادفی)، سنجه‌ها"],
        ["src/models.py", "فضای ژنی (جدول ۱)، decode، سقف‌های درخت، سازندهٔ logit/tree/rf/gb"],
        ["src/moo.py", "مسئلهٔ pymoo، NSGA-II با توقف صبورانه، ذخیرهٔ نتایج (pickle)"],
        ["src/baselines.py", "CP استاندارد و Mondrian با ابرپارامترهای پیش‌فرض (بخش ۴٫۲ مقاله)"],
        ["src/analysis.py", "جدول ۳، جدول‌های ۴–۷ (چندک‌های مکمل)، فریدمن/نمنیی"],
        ["src/plots.py", "نمودار جبهه‌های میانگین (سبک شکل‌های ۱–۵ مقاله) و مقایسهٔ مدل‌ها"],
        ["src/case_study.py", "جدول ۸: منصفانه‌ترین درخت در Adult به تفکیک گروه"],
        ["src/hypervolume.py", "HV برای آزمایش ۲×۴ + ویلکاکسون/فریدمن"],
        ["src/summary.py", "همهٔ جدول‌ها در یک فایل (summary_final.txt) + نمودار میله‌ای HV"],
        ["experiments/run_compas.py", "اجرای چند-seedِ NSGA-II (قابل ادامه، موازی با joblib)"],
    ], widths=[3.6, 11.6], font_size=9)
    caption(doc, "جدول ۲: ساختار کد پروژه.")
    para(doc, "نکته‌های مهندسی که در مسیر یاد گرفتیم و در کد ماند: (۱) خروجی هر اجرا در یک فایل "
              "pickle با نام‌گذاری {dataset}_{clf}[_{score}]_seed{S}_pop{P}_gen{G}.pkl ذخیره می‌شود "
              "و اگر موجود باشد از نو اجرا نمی‌شود (قابل ادامه). (۲) بارگذاری pickleها از اسکریپت "
              "دیگر ممکن است با خطای «RunResult در __main__ یافت نشد» روبه‌رو شود؛ یک "
              "unpickler مقاوم در moo.py این را حل کرد. (۳) اجرای موازی با joblib (n-jobs=2)"
              "زمان کل را حدود نصف کاهش داد. (۴) نتایج همهٔ اجراها در results/ و شکل‌ها در "
              "results/figs/ است؛ این پوشه‌ها در .gitignore هستند تا مخزن سبک بماند.")
    para(doc, "مدل LogisticRegression بدون StandardScaler اجرا می‌شود؛ در کد نویسندگان StandardScaler وارد شده ولی در مسیر یادگیری فراخوانی نمی‌شود، بنابراین حذف مقیاس‌گذار انتخابی برای وفاداری به پیاده‌سازی آنان است.")


def section_results_repro(doc):
    h1(doc, "نتایج بازتولید", num=5)

    h2(doc, "۵٫۱ اعتبار پوشش (جدول ۳)")
    para(doc, "اولین چیزی که باید درست باشد، تضمین اصلی روش است: نرخ پوشش تجربی باید به 1−α نزدیک "
              "باشد. جدول ۳ خلاصهٔ نتایج آزمون برای مدل‌هایی است که کامل اجرا شدند. همهٔ اعداد در "
              "محدودهٔ انتظار هستند و خطای استاندارد روی seedها کوچک است — بازتولید از این نظر "
              "موفق است.")
    make_table(doc, [
        ["دیتاست / مدل", "α=0.05", "α=0.10", "α=0.20", "seedها"],
        ["Adult / logit (hinge)", "0.9515 ± 0.0033", "0.8994 ± 0.0050", "0.7999 ± 0.0055", "10"],
        ["Adult / tree (hinge)", "0.9520 ± 0.0028", "0.9014 ± 0.0042", "0.8073 ± 0.0084", "10"],
        ["Adult / tree (APS)", "0.9514 ± 0.0030", "0.8981 ± 0.0024", "0.8025 ± 0.0091", "5"],
        ["COMPAS / logit (hinge)", "0.9468 ± 0.0143", "0.8907 ± 0.0131", "0.7950 ± 0.0118", "10"],
        ["COMPAS / tree (hinge)", "0.9524 ± 0.0106", "0.8952 ± 0.0150", "0.8040 ± 0.0137", "10"],
        ["COMPAS / tree (APS)", "0.9537 ± 0.0067", "0.8998 ± 0.0078", "0.7965 ± 0.0141", "5"],
    ], widths=[4.4, 2.9, 2.9, 2.9, 1.6], font_size=9)
    caption(doc, "جدول ۳: نرخ پوشش تجربی روی آزمون (میانگین ± انحراف معیار روی seedها) — معادل جدول ۳ مقاله.")

    h2(doc, "۵٫۲ جبهه‌ها و چکیده‌های درصدی")
    para(doc, "شکل‌های ۱ و ۲ از جبهه‌های hinge در تقسیم اصلاح‌شده ساخته شده‌اند؛ هر نقطه/خط بر اساس نتایج والیدیشن است. در مقایسهٔ COMPAS، جبههٔ درخت در میانگین seedها شکاف کم‌تری از logit نشان می‌دهد، اما اندازهٔ مجموعه نیز باید هم‌زمان دیده شود. اعداد دقیق این اجرای کوچک را به‌عنوان برآورد توصیفی می‌خوانیم.")
    add_figure(doc, "compas_compare_fronts.png", "شکل ۱: جبهه‌های hinge در COMPAS، تقسیم اصلاح‌شده (والیدیشن، α=0.10).")
    add_figure(doc, "adult_logit_front.png", "شکل ۲: جبههٔ hinge برای Adult/logit، تقسیم اصلاح‌شده (۱۰ seed).")
    para(doc, "برای نمونه، میانگین Adult/logit hinge در جدول زیر خلاصه شده است. این جدول صرفاً میانگین‌های جبههٔ اصلاح‌شده را نشان می‌دهد؛ آزمون معناداری در برابر خطوط پایه گزارش نمی‌شود، چون شواهد قبلی از تقسیم اشتباه بودند و فایل‌های خطوط پایه برای همهٔ سلول‌ها کامل نیستند.")
    make_table(doc, [
        ["ردیف", "f1 والیدیشن", "f2 والیدیشن", "f1 آزمون", "f2 آزمون"],
        ["min", "1.8664", "0.9392", "1.8675", "0.9890"],
        ["Q1", "1.8701", "0.8340", "1.8711", "0.8784"],
        ["Q2", "1.8720", "0.7747", "1.8735", "0.8025"],
        ["Q3", "1.8742", "0.7219", "1.8759", "0.7767"],
        ["max", "1.8783", "0.6365", "1.8803", "0.6343"],
    ], widths=[1.6, 3.2, 2.9, 3.1, 2.9], font_size=9)
    caption(doc, "جدول ۴: چکیدهٔ درصدی Adult/logit hinge در تقسیم اصلاح‌شده؛ میانگین ۱۰ seed، بدون ادعای معناداری.")
    para(doc, "تفسیر منصفانه: چندهدفه‌سازی یک منوی مصالحه می‌سازد؛ جبهه به‌تنهایی تضمین نمی‌کند که هر نقطه روی آزمون بهتر از هر خط پایه باشد. دیتاست‌های Diabetes و Nursery و مدل Random Forest اجرا نشده‌اند. داده‌های تمیزشده از مخزن نویسندگان گرفته شده و از خام دوباره پیش‌پردازش نشده‌اند.")

def section_case(doc):
    h1(doc, "مطالعهٔ موردی: منصفانه‌ترین درخت در Adult (جدول ۸ مقاله)", num=6)
    para(doc, "مطالعهٔ موردی با تقسیم اصلاح‌شده انجام شد. برای هر یک از پنج seed، ابتدا روی جبههٔ والیدیشن منصفانه‌ترین مدلِ سازگار با بودجهٔ کاراییِ CP استاندارد انتخاب شد؛ سپس معیارها روی آزمون محاسبه و در پنج seed میانگین گرفته شد. بنابراین انتخاب روی آزمون انجام نشده است.")
    make_table(doc, [
        ["گروه", "پوشش (آزمون)", "اندازهٔ مجموعه (آزمون)"],
        ["مرد", "0.899", "1.709"],
        ["زن", "0.909", "1.534"],
        ["کل", "0.902", "1.651"],
    ], widths=[3.4, 4.6, 5.2], font_size=9.5)
    caption(doc, "جدول ۵: مطالعهٔ موردی با بودجهٔ کارایی استاندارد؛ میانگین پنج seed، α=0.10.")
    para(doc, "شکاف پوشش میان دو گروه حدود یک واحد درصد است و اندازهٔ مجموعه‌ها برابر نیست؛ این همان نوع مصالحه‌ای است که در مقاله مطرح می‌شود. برای حساسیت‌سنجی، اگر قید بودجه حذف شود، میانگین پنج seed در آزمون برای مرد 0.903/1.739، زن 0.908/1.561 و کل 0.905/1.681 است؛ این اعداد به جدول ۸ مقاله (0.903/1.733، 0.907/1.544، 0.904/1.670) نزدیک‌اند. تعداد seedها و بودجهٔ جست‌وجو کمتر از مقاله است، پس این مقایسه را بازتولید عددی دقیق نمی‌نامیم.")

def section_improvements(doc):
    h1(doc, "بهبودها: APS و تقویت گرادیان (آزمایش ۲×۴)", num=7)

    h2(doc, "۷٫۱ طراحی آزمایش ۲×۴")
    para(doc, "برای اینکه مقایسه‌ها منصفانه و «جفت‌شده» باشند، برای هر سلول (مدل، نمره) با "
              "seedهای هم‌شمار اجرا کردیم: hinge با ۱۰ seed برای logit/tree و ۵ یا ۳ seed برای gb؛ "
              "APS با ۵ seed در COMPAS و ۳–۵ seed در Adult. جمعاً ۷۶ اجرای NSGA-II در ماتریس اصلاح‌شده؛ خروجی‌های قبلیِ تقسیم اشتباه از نتیجه‌گیری کنار گذاشته شدند. هر اجرا "
              "همان پروتکل بخش ۳ را دارد و تنها score عوض می‌شود. برای هر اجرا، HV جبههٔ "
              "والیدیشن با نرمال‌سازی سراسری (f1 → [min, K]، f2 → [0, max]) و نقطهٔ مرجع "
              "(1.05,1.05) حساب شد.")

    h2(doc, "۷٫۲ نتیجهٔ اصلی: HV جدول ۲×۴")
    make_table(doc, [
        ["دیتاست", "logit/hinge", "logit/APS", "tree/hinge", "tree/APS", "gb/hinge", "gb/APS"],
        ["COMPAS", "0.840", "0.711", "0.924", "0.801", "0.995", "0.820"],
        ["Adult", "0.687", "0.590", "0.942", "0.926", "0.614", "1.003*"],
        ["شمار seed", "10 / 10", "5 / 5", "10 / 10", "5 / 5", "5 / 3", "5 / 3"],
    ], widths=[2.0, 2.2, 2.2, 2.2, 2.2, 2.2, 2.2], font_size=9)
    caption(doc, "جدول ۶: حجم بیشینه (HV) جبهه‌های والیدیشن — میانگین روی seedها؛ بالاتر = بهتر. "
                 "عدد پررنگ = بهترین HV آن دیتاست. ستون «شمار seed» برای COMPAS/Adult جداست.")
    para(doc, "در تقسیم اصلاح‌شده، میانگین HV روی COMPAS به‌ترتیب برای logit/tree/gb در hinge حدود 0.840/0.924/0.995 و در APS حدود 0.711/0.801/0.820 است. این ترتیب در دادهٔ فعلی توصیفی است؛ با پنج seed برای GB و APS، دربارهٔ برتری آماری ادعای قطعی نمی‌کنیم. در Adult، tree با hinge و GB با APS بالاترین میانگین HV را دارند؛ شواهد توصیفی است. آزمون‌های آماری و نمودارهای مربوط به تقسیم قدیمی مبنای نتیجه‌گیری اصلاح‌شده نیستند.")
    add_figure(doc, "hv_barplot_compas.png",
               "شکل ۳: مقایسهٔ HV در COMPAS — آبی hinge، نارنجی APS؛ میله‌ها میانگین ± انحراف معیار.")
    add_figure(doc, "hv_barplot_adult.png",
               "شکل ۴: مقایسهٔ HV در Adult.")

    h2(doc, "۷٫۳ پاسخ به پرسش‌های پژوهش")
    bullet(doc, "آیا APS جبههٔ بهتری می‌سازد؟ در ۵ مورد از ۶ مقایسه میانگین HV hinge بیشتر بود؛ اما با شمار seed محدود، این فقط توصیفی است. دربارهٔ برتری آماری یا شکاف آزمون نتیجه‌گیری نمی‌کنیم.")
    bullet(doc, "آیا gb برنده است؟ میانگین HV آن روی COMPAS/hinge و Adult/APS بالاتر است؛ با شمار seed محدود، "
                "این مشاهده توصیفی است و برتری آماری را ثابت نمی‌کند.")
    bullet(doc, "آیا بازتولید کامل است؟ خیر. خط لوله اجرا شد، اما بودجهٔ جست‌وجو کمتر، برخی seedها محدود، و دو dataset و RF اجرا نشده‌اند. نتایج توصیفی‌اند.")

    h2(doc, "۷٫۴ تحلیل خطا و درس‌ها")
    para(doc, "سه نکتهٔ مهم: (۱) APS تصادفی استفاده شد تا از اشباع نسخهٔ غیرتصادفی در دو کلاس جلوگیری شود. (۲) خطای تقسیم داده در بازبینی کشف و اصلاح شد؛ همهٔ نتایج قدیمی از استدلال‌ها حذف شدند. (۳) شمار seed کم است، پس نتایج این پروژه توصیفی‌اند و برای ادعای تعمیم‌پذیری به آزمون‌های قوی‌تر نیاز است.")


def section_limitations(doc):
    h1(doc, "محدودیت‌ها", num=8)
    bullet(doc, "تنظیمات کاهش‌یافتهٔ NSGA-II: جمعیت ۲۰ و نسل ۱۵ به‌جای ۵۰ و ۲۰۰ (زمان یک seed "
                "Adult/logit ≈ ۵–۸ دقیقه حتی با موازی‌کاری).")
    bullet(doc, "تعداد seedها برای همهٔ سلول‌ها ۱۰ نیست (۳–۵ برای gb و APS)؛ توان آماری آزمون‌های "
                "آزمون‌های نسخهٔ قبل به‌دلیل تقسیم اشتباه کنار گذاشته شدند؛ تکرار آزمون با دادهٔ اصلاح‌شده و seedهای بیشتر لازم است.")
    bullet(doc, "دو دیتاست Diabetes و Nursery و مدل rf اجرا نشدند؛ برای پایان‌نامه/گسترش آینده "
                "باقی‌اند.")
    bullet(doc, "reproducibility عددی کامل: pymoo متفاوت از NSGA-II اختصاصی مقاله؛ سقف‌ها و "
                "کدگذاری ژن‌ها (مثلاً لگاریتمی برای C و tol) از مصالحه‌های پیاده‌سازی‌اند.")
    bullet(doc, "APS در همه‌جا با seed ثابت نویز اجرا شد؛ ممکن است واریانس جبهه‌های APS کمی بیش از "
                "واقع گزارش شده باشد.")


def section_conclusion(doc):
    h1(doc, "نتیجه‌گیری", num=9)
    para(doc, "خط لولهٔ اصلی مقاله پیاده‌سازی و ماتریس آزمایشی محدود اجرا شد. تقسیم دادهٔ نهایی ۴۰/۱۰/۲۵/۲۵ است؛ خطای تقسیم نسخهٔ اولیه و خروجی‌های قدیمی صریحاً افشا شده و از نتیجه‌گیری کنار گذاشته شده‌اند. پوشش در نتایج اصلاح‌شده نزدیک مقدار اسمی است. در میانگین‌های توصیفی، COMPAS/GB-hinge بالاترین HV را دارد (0.995) و در Adult، برنده بسته به score متفاوت است. چون بودجهٔ جست‌وجو کاهش‌یافته و برخی سلول‌ها فقط سه یا پنج seed دارند، این اعداد اثبات برتری آماری نیستند. بهبودهای APS و HistGradientBoosting ارزیابی شدند؛ دامنهٔ محدود و نتیجه‌های توصیفی، مهم‌ترین محدودیت این بازتولید آموزشی است. داده‌های تمیزشده از مخزن نویسندگان آمده‌اند؛ Diabetes، Nursery و Random Forest اجرا نشده‌اند.")


def section_refs(doc):
    h1(doc, "مراجع", num=10)
    para(doc, "García-Galindo, A., López-De-Castro, M., & Armañanzas, R. (2025). Fair prediction sets "
              "through multi-objective hyperparameter optimization. Machine Learning, 114(27). "
              "https://doi.org/10.1007/s10994-024-06721-w", rtl=False, first_indent=0, size=11)
    para(doc, "Romano, Y., Sesia, M., & Candès, E. (2020). Classification with valid and adaptive "
              "coverage. NeurIPS.", rtl=False, first_indent=0, size=11)
    para(doc, "Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. "
              "Springer.", rtl=False, first_indent=0, size=11)
    para(doc, "Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). A fast and elitist "
              "multiobjective genetic algorithm: NSGA-II. IEEE TEC, 6(2).", rtl=False, first_indent=0, size=11)
    para(doc, "Blank, J., & Deb, K. (2020). pymoo: Multi-objective optimization in Python. IEEE Access 8.",
         rtl=False, first_indent=0, size=11)
    para(doc, "Baniecki, H., & Biecek, P. (2022). crepes: A Python Package for Generating Conformal Regressors and Predictive Systems. COPA.",
         rtl=False, first_indent=0, size=11)
    para(doc, "Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. JMLR 12.",
         rtl=False, first_indent=0, size=11)
    spacer(doc, 12)
    para(doc, "فهرست پیوست‌ها: results_splitfix/summary_final.txt (خلاصهٔ نتایج اصلاح‌شده)، نتایج و شکل‌های به‌روزشده و مخزن کد GitHub.", size=10.5,
         color=(0x55, 0x55, 0x55))


def main():
    doc = setup_document()
    cover(doc)
    abstract(doc)
    section_intro(doc)
    section_background(doc)
    section_method(doc)
    section_implementation(doc)
    section_results_repro(doc)
    section_case(doc)
    section_improvements(doc)
    section_limitations(doc)
    section_conclusion(doc)
    section_refs(doc)
    doc.save(str(OUT))
    print(f"[saved] {OUT}")


if __name__ == "__main__":
    main()
