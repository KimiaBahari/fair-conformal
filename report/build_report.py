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
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "report" / "figures"
OUT = Path(__file__).resolve().parent / "fair_conformal_report.docx"

FONT_FA = "Vazirmatn"    # Persian typeface bundled with the project under slides/fonts/
FONT_FA_ALT = "Tahoma"
FONT_EN = "Calibri"

BODY = 12          # pt
H1 = 16
H2 = 14
TITLE = 24

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def make_corrected_hv_figures():
    """Create corrected-split HV figures from the reported means and SDs."""
    FIG.mkdir(parents=True, exist_ok=True)
    data = {
        "COMPAS": {
            "hinge": ([0.8395, 0.9242, 0.9948], [0.1881, 0.0592, 0.0621]),
            "APS": ([0.7108, 0.8012, 0.8196], [0.1121, 0.0657, 0.0647]),
        },
        "Adult": {
            "hinge": ([0.6871, 0.9423, 0.6141], [0.0846, 0.0766, 0.1813]),
            "APS": ([0.5902, 0.9259, 1.0026], [0.1181, 0.0093, 0.0075]),
        },
    }
    for dataset, values in data.items():
        fig, ax = plt.subplots(figsize=(8.0, 4.2), constrained_layout=True)
        xs = [0, 1, 2]
        width = 0.34
        for j, score in enumerate(("hinge", "APS")):
            means, stds = values[score]
            pos = [x + (j - 0.5) * width for x in xs]
            ax.bar(pos, means, width, yerr=stds, capsize=4,
                   label=score, color=("#3569a8" if score == "hinge" else "#e38b35"),
                   edgecolor="white", linewidth=0.6)
        ax.set_xticks(xs, ["Logit", "Tree", "GB"])
        ax.set_ylabel("Validation hypervolume (mean ± SD)")
        ax.set_title(f"{dataset}: corrected-split hypervolume")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(frameon=False)
        fig.savefig(FIG / f"hv_{dataset.lower()}_corrected.png", dpi=180)
        plt.close(fig)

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
    para(doc, "این گزارش نسخهٔ اصلاح‌شدهٔ یک بازتولید محدود و دو گسترش از مقالهٔ «مجموعه‌های پیش‌بینی "
              "منصفانه از طریق بهینه‌سازی چندهدفهٔ ابرپارامتر» است. روش مقاله، پیش‌بینی هم‌نوا را با "
              "NSGA-II ترکیب می‌کند تا اندازهٔ مجموعهٔ پیش‌بینی (f1) و شکاف پوشش گروه‌ها (f2) را "
              "هم‌زمان کمینه کند. یک خطای تقسیم داده در نسخهٔ اولیه اصلاح شد و نتایج گزارش‌شده در این "
              "نسخه بر split برابر ۴۰/۱۰/۲۵/۲۵ استوارند. دامنهٔ آزمایش اصلاح‌شده شامل دو امتیاز "
              "hinge و APS و سه طبقه‌بند logit، tree و gradient boosting است؛ تعداد seedها بین ۳ تا ۱۰ "
              "متغیر است. علاوه بر آن، یک سلول Diabetes/tree/hinge با سه seed و دو اجرای تک‌seedی COMPAS با سقف pop=50 و gen=200 افزوده شد؛ اجرای COMPAS زودتر از سقف به‌دلیل معیار توقف متوقف شد. یافته‌های HV و آزمون‌های آماری کوچک‌نمونه توصیفی و اکتشافی‌اند؛ این پروژه ادعای بازتولید کامل عددی مقاله یا برتری آماری قطعی ندارد.", size=11.5)

    h2(doc, "نمای کلی مطالعه")
    make_table(doc, [
        ["داده‌ها", "تقسیم", "ماتریس آزمایش", "معیار گزارش"],
        ["Adult و COMPAS", "۴۰/۱۰/۲۵/۲۵", "hinge و APS × logit و tree و GB", "HV روی validation؛ پوشش و f2 روی test"],
        ["Diabetes (یک سلول)", "۴۰/۱۰/۲۵/۲۵", "hinge × tree؛ 3 seed", "پوشش، اندازه و شکاف روی test"],
    ], widths=[3.2, 2.6, 5.4, 4.4], font_size=8.5)

    h2(doc, "اصلاحی که مبنای نتایج شد")
    make_table(doc, [
        ["تقسیم نسخهٔ اولیه", "تقسیم اصلاح‌شده", "نمونهٔ COMPAS، seed=1"],
        ["45 / 11.25 / 18.75 / 25", "40 / 10 / 25 / 25", "2884 / 722 / 1804 / 1804"],
    ], widths=[4.8, 4.5, 5.5], font_size=8.5)

    h2(doc, "یافتهٔ نمونه و شیوهٔ تفسیر")
    para(doc, "در Adult/GB/APS، نقطهٔ کمترین f2 در validation برای هر یک از سه seed انتخاب شد؛ میانگین "
              "f2 از 0.0029 واحد درصد در validation به 0.4202 واحد درصد در test رسید و پوشش test "
              "میانگین 0.9019 بود. این نمونه نشان می‌دهد ارزیابی test را باید جدا از انتخاب validation "
              "نگه داشت؛ با سه seed، نتیجه توصیفی است و ادعای برتری قطعی نمی‌سازد.", size=10.5)
    para(doc, "واژگان کلیدی: پیش‌بینی هم‌نوا؛ انصاف الگوریتمی؛ NSGA-II؛ جبههٔ پارتو؛ APS؛ حجم بیشینه",
         size=9.5, bold=True, align="right", first_indent=0, space_after=4)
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
    para(doc, "هدف این پروژه بازتولید محدود روش مقاله و ارزیابی دو گسترش است: نمرهٔ APS و طبقه‌بند "
              "تقویت گرادیان. آزمایش‌ها با split اصلاح‌شده و بودجهٔ محاسباتی کمتر از مقاله اجرا شدند؛ "
              "بنابراین این کار را بازتولید کامل یا دقیق تلقی نمی‌کنیم. پرسش‌های پژوهش:")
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
    para(doc, "دیتاست‌های مقاله شامل Adult، COMPAS، Diabetes و Nursery هستند. ماتریس کامل ۲×۳ این پروژه "
              "روی Adult و COMPAS اجرا شد؛ برای Diabetes یک سلول tree/hinge با سه seed افزوده شد، اما "
              "سایر سلول‌های Diabetes و Nursery اجرا نشدند. فایل‌های پاک‌سازی‌شدهٔ منتشرشده در مخزن نویسندگان استفاده شدند و آماده‌سازی از دادهٔ "
              "خام مستقلاً بازسازی نشد. در split اصلاح‌شده ابتدا ۲۵٪ داده برای آزمون جدا می‌شود؛ از "
              "۷۵٪ باقی‌مانده یک‌سوم برای validation و دوسوم برای train+calibration اختصاص می‌یابد؛ "
              "سپس train+calibration با نسبت ۸۰/۲۰ به proper-train و calibration تقسیم می‌شود. "
              "نسبت نهایی proper-train/calibration/validation/test برابر ۴۰٪/۱۰٪/۲۵٪/۲۵٪ است. "
              "تقسیم‌ها stratified روی زوج (برچسب، ویژگی حساس) هستند. برای COMPAS با seed=1، اندازهٔ "
              "بخش‌ها به‌ترتیب proper-train=2884، calibration=722، validation=1804 و test=1804 است. "
              "آزمون split، نسبت‌ها، عدم هم‌پوشانی و پوشش کامل indexها را بررسی می‌کند.")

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
        ["src/data.py", "بارگذاری داده‌های پاک‌سازی‌شده و split چینه‌ای ۴۰/۱۰/۲۵/۲۵"],
        ["src/conformal.py", "نمره‌های hinge، CP استاندارد، CP Mondrian، APS (تصادفی)، سنجه‌ها"],
        ["src/models.py", "فضای ژنی (جدول ۱)، decode، سقف‌های درخت، سازندهٔ logit/tree/rf/gb"],
        ["src/moo.py", "مسئلهٔ pymoo، NSGA-II با توقف صبورانه، ذخیرهٔ نتایج (pickle)"],
        ["src/baselines.py", "CP استاندارد و Mondrian با ابرپارامترهای پیش‌فرض (بخش ۴٫۲ مقاله)"],
        ["src/analysis.py", "جدول ۳، جدول‌های ۴–۷ (چندک‌های مکمل)، فریدمن/نمنیی"],
        ["src/plots.py", "نمودار جبهه‌های میانگین (سبک شکل‌های ۱–۵ مقاله) و مقایسهٔ مدل‌ها"],
        ["src/case_study.py", "جدول ۸: منصفانه‌ترین درخت در Adult به تفکیک گروه"],
        ["src/hypervolume.py", "HV برای ماتریس ۲×۳ + ویلکاکسون/فریدمن"],
        ["src/summary.py", "همهٔ جدول‌ها در یک فایل (summary_final.txt) + نمودار میله‌ای HV"],
        ["experiments/run_compas.py", "اجرای چند-seedِ NSGA-II (قابل ادامه، موازی با joblib)"],
    ], widths=[3.6, 11.6], font_size=9)
    caption(doc, "جدول ۲: ساختار کد پروژه.")
    para(doc, "نکته‌های مهندسی که در مسیر یاد گرفتیم و در کد ماند: (۱) خروجی هر اجرا در یک فایل "
              "pickle با نام‌گذاری {dataset}_{clf}[_{score}]_seed{S}_pop{P}_gen{G}.pkl ذخیره می‌شود "
              "و اگر موجود باشد از نو اجرا نمی‌شود (قابل ادامه). (۲) بارگذاری pickleها از اسکریپت "
              "دیگر ممکن است با خطای «RunResult در __main__ یافت نشد» روبه‌رو شود؛ یک "
              "unpickler مقاوم در moo.py این را حل کرد. (۳) اجرای موازی با joblib (n-jobs=2)"
              "زمان کل را حدود نصف کاهش داد. (۴) pickleهای اجرایی در results/ یا مسیر نتایج انتخاب‌شده نگهداری می‌شوند؛ نتایج اصلاح‌شدهٔ "
              "قابل اشتراک در results_splitfix/ قرار دارند و فایل‌های حجیم/خصوصی باید مطابق .gitignore مدیریت شوند.")


def section_results_repro(doc):
    h1(doc, "نتایج بازتولید محدود", num=5)
    h2(doc, "۵٫۱ پوشش روی آزمون")
    para(doc, "در α=0.10، میانگین‌های موجود پس از اصلاح split عبارت‌اند از COMPAS/logit با hinge برابر "
              "0.891، COMPAS/tree با hinge برابر 0.895، Adult/logit با hinge برابر 0.899 و Adult/tree "
              "با hinge برابر 0.901. برای COMPAS، مجموعهٔ calibration در split گزارش‌شده ۷۲۲ نمونه "
              "دارد؛ ازاین‌رو مقدار 0.891 و دیگر برآوردها باید با توجه به تعداد seed محدود و خطای "
              "نمونه‌گیری تفسیر شوند. در سلول افزودهٔ Diabetes/tree/hinge، پوشش test میانگین 0.9041 "
              "(SD=0.0063) در سه seed بود. این مقادیر توصیفی‌اند و پوشش شرطی یا برابری گروهی را اثبات نمی‌کنند.")
    make_table(doc, [["دیتاست / مدل", "پوشش test (α=0.10)"],
                ["COMPAS / logit / hinge", "0.891"],
                ["COMPAS / tree / hinge", "0.895"],
                ["Adult / logit / hinge", "0.899"],
                ["Adult / tree / hinge", "0.901"],
                ["Diabetes / tree / hinge (n=3)", "0.904"]], widths=[7.0, 4.0], font_size=9)
    caption(doc, "جدول ۳: نمونه‌ای از میانگین پوشش test در split اصلاح‌شده؛ نتایج توصیفی‌اند.")

    h2(doc, "۵٫۲ خطوط پایهٔ پیش‌فرض")
    para(doc, "خلاصهٔ میانگین‌های test برای baselineهای standard و Mondrian از CSVهای اصلاح‌شده محاسبه "
              "شده است. f2 برحسب واحد درصد و f1 برحسب تعداد متوسط برچسب در مجموعه است. n تعداد seedهای "
              "هر سطر را نشان می‌دهد.")
    make_table(doc, [["داده/مدل", "روش", "n", "f1 test", "f2 test (%)", "Coverage"],
                ["Adult/logit", "Standard", "5", "1.9845", "2.8141", "0.8981"],
                ["Adult/logit", "Mondrian", "5", "1.9811", "1.2354", "0.8974"],
                ["Adult/tree", "Standard", "5", "1.6549", "1.5167", "0.9019"],
                ["Adult/tree", "Mondrian", "5", "1.6574", "1.3298", "0.9024"],
                ["Adult/GB", "Standard", "5", "1.5079", "2.2186", "0.9008"],
                ["Adult/GB", "Mondrian", "5", "1.5060", "0.7367", "0.9002"],
                ["COMPAS/logit", "Standard", "5", "1.5422", "3.1580", "0.8984"],
                ["COMPAS/logit", "Mondrian", "5", "1.5384", "1.5357", "0.8979"],
                ["COMPAS/tree", "Standard", "5", "1.9401", "0.3377", "0.9783"],
                ["COMPAS/tree", "Mondrian", "5", "1.9375", "4.4805", "0.9771"],
                ["COMPAS/GB", "Standard", "5", "1.5861", "1.6894", "0.9012"],
                ["COMPAS/GB", "Mondrian", "5", "1.5854", "2.3582", "0.9014"]],
          widths=[3.1, 2.2, 1.0, 2.0, 2.2, 2.0], font_size=8)
    caption(doc, "جدول ۴: baselineهای اصلاح‌شده روی test؛ خلاصهٔ کامل validation/test در results_splitfix/baseline_summary.csv.")
    para(doc, "این baselineها با ابرپارامترهای پیش‌فرض (با سقف عمق درخت مطابق پروتکل پروژه) ارزیابی "
              "شده‌اند. اختلاف پوشش و اندازه بین classifierها نشان می‌دهد baseline باید هم‌زمان با "
              "روش بهینه‌سازی و با seedهای همسان تفسیر شود؛ از این جدول به‌تنهایی نتیجهٔ برتری کلی "
              "یک روش گرفته نمی‌شود. به‌طور خاص، baseline استاندارد COMPAS/tree میانگین اندازهٔ "
              "1.9401 از 2 برچسب و پوشش 0.9783 دارد؛ یعنی تقریباً همیشه مجموعهٔ کامل را برمی‌گرداند. "
              "پوشش بالای این baseline به‌تنهایی نشانهٔ پیش‌بینی مفید یا منصفانه‌تر نیست.")


def section_case(doc):
    h1(doc, "مطالعهٔ موردی: درخت Adult و انتخاب منصفانه", num=6)
    para(doc, "برای هر یک از پنج seed، نقطهٔ کمترین f2 روی جبههٔ validation انتخاب شد، مشروط بر اینکه "
              "f1 از baseline استاندارد همان seed بیشتر نباشد؛ سپس همان مدل روی validation و test "
              "ارزیابی و نتایج روی seedها میانگین‌گیری شد. بدین‌ترتیب انتخاب مدل با test انجام نشده است.")
    make_table(doc, [["گروه", "Coverage test", "اندازهٔ مجموعه test"],
                ["Male", "0.899", "1.709"],
                ["Female", "0.909", "1.534"],
                ["Overall", "0.902", "1.651"]], widths=[4.0, 4.0, 5.0], font_size=9)
    caption(doc, "جدول ۵: Adult/tree با بودجهٔ کارایی standard؛ میانگین روی پنج seed.")
    para(doc, "برای مقایسه، حالت بدون بودجه به‌ترتیب برای Male برابر 0.903/1.739، برای Female "
              "0.908/1.561 و برای Overall برابر 0.905/1.681 (coverage/set size) است. مقادیر مقاله "
              "0.903/1.733، 0.907/1.544 و 0.904/1.670 هستند. مقایسه کیفی است؛ تعداد seed و بودجهٔ "
              "بهینه‌سازی این پروژه از مقاله کمتر است. خروجی هر seed در "
              "results_splitfix/case_study_adult_tree.txt ثبت شده است.")


def section_improvements(doc):
    h1(doc, "گسترش‌ها: APS و تقویت گرادیان", num=7)
    h2(doc, "۷٫۱ ماتریس اصلاح‌شدهٔ ۲×۳")
    para(doc, "ماتریس اجراشده دو امتیاز {hinge, APS} و سه مدل {logit, tree, gb} را دربرمی‌گیرد؛ RF "
              "اجرا نشده است. مقادیر HV بر validation محاسبه شده‌اند و به‌صورت میانگین (انحراف معیار) "
              "روی seedهای در دسترس گزارش می‌شوند. تعداد seedها در سلول‌ها یکسان نیست.")
    make_table(doc, [["داده", "Logit hinge", "Logit APS", "Tree hinge", "Tree APS", "GB hinge", "GB APS"],
                ["COMPAS", "0.8395 (0.1881), n=10", "0.7108 (0.1121), n=5",
                 "0.9242 (0.0592), n=10", "0.8012 (0.0657), n=5",
                 "0.9948 (0.0621), n=5", "0.8196 (0.0647), n=5"],
                ["Adult", "0.6871 (0.0846), n=10", "0.5902 (0.1181), n=5",
                 "0.9423 (0.0766), n=10", "0.9259 (0.0093), n=5",
                 "0.6141 (0.1813), n=3", "1.0026 (0.0075), n=3"]],
          widths=[1.7, 2.3, 2.3, 2.3, 2.3, 2.3, 2.3], font_size=7.2)
    caption(doc, "جدول ۶: HV روی validation؛ اعداد به‌صورت میانگین (SD) و n seed گزارش شده‌اند.")
    add_figure(doc, "hv_compas_corrected.png", "شکل ۳: HV روی validation برای COMPAS؛ split اصلاح‌شده.")
    add_figure(doc, "hv_adult_corrected.png", "شکل ۴: HV روی validation برای Adult؛ split اصلاح‌شده.")
    para(doc, "در COMPAS، میانگین HV برای GB از tree و logit بیشتر است؛ در Adult، tree بالاترین HV "
              "hinge را دارد و GB با APS بالاترین مقدار APS را ثبت می‌کند. در Adult/GB/APS مقدار "
              "HV=1.0026 (SD=0.0075) بر پایهٔ سه seed است. در مقابل Adult/GB/hinge مقدار "
              "0.6141 (SD=0.1813) و n=3 دارد؛ از آن نتیجهٔ پایدار یا برتری نمی‌گیریم.")
    para(doc, "آزمایش تکمیلی COMPAS با جمعیت 50 و سقف 200 نسل برای seed=1 انجام شد. با معیار توقف "
              "patience، اجرای tree در نسل 15 و logit در نسل 25 متوقف شد؛ بنابراین سقف 200 نسل "
              "تکمیل نشد. با نرمال‌سازی مشترک درون هر classifier، HV جبههٔ tree از 1.0619 به "
              "1.0942 و logit از 0.5675 به 0.6217 تغییر کرد. این مقایسهٔ تک‌seedی اکتشافی است. "
              "جزئیات و بازهٔ اهداف در results_splitfix/extended_runs_summary.txt آمده است.")
    para(doc, "همچنین یک سلول Diabetes/tree/hinge با سه seed افزوده شد. با انتخاب نقطهٔ کمترین f2 "
              "validation در هر seed، میانگین پوشش test برابر 0.9041، اندازهٔ مجموعه 2.0980 و "
              "شکاف پوشش f2 برابر 1.1730 واحد درصد بود (SD به‌ترتیب 0.0063، 0.0253 و 0.2924). "
              "این تنها یک سلول تکمیلی است و به معنی پوشش کامل آزمایش‌های Diabetes نیست.")
    h2(doc, "۷٫۲ آزمون‌های آماری اکتشافی")
    para(doc, "آزمون‌ها پس از بازتولید corrected split دوباره اجرا شدند. مقادیر p تعدیل چندگانه نشده‌اند؛ "
              "به‌ویژه Friedman با n=3 یا 5 و Wilcoxon با n=3 تا 5 قدرت محدودی دارند.")
    make_table(doc, [["آزمون", "مقایسه", "n", "p"],
                ["Wilcoxon", "COMPAS logit/tree/GB: hinge vs APS", "5 هرکدام", "0.0625 هرکدام"],
                ["Wilcoxon", "Adult logit/tree/GB: hinge vs APS", "5/5/3", "0.0625/0.625/0.25"],
                ["Friedman", "COMPAS hinge / APS", "5/5", "0.0743/0.0224"],
                ["Friedman", "Adult hinge / APS", "3/3", "0.2636/0.0498"]],
          widths=[2.3, 7.0, 2.0, 3.2], font_size=8.5)
    para(doc, "برای Wilcoxon دوطرفهٔ دقیق با پنج جفت اختلاف غیرصفر، کمترین p قابل‌دستیابی 0.0625 است؛ "
              "بنابراین سه مقدار COMPAS در حد تفکیک‌پذیری آزمون با n=5 قرار دارند و به‌تنهایی شاهد "
              "برتری نیستند. Friedman برای Adult/APS با n=3 و p=0.0498 شکننده است. همهٔ آزمون‌ها "
              "اکتشافی‌اند و p-valueها برای چندگانه‌بودن مقایسه‌ها تعدیل نشده‌اند.")
    h2(doc, "۷٫۳ Adult/GB/APS: شکاف پوشش validation و test")
    para(doc, "در هر seed نقطهٔ کمترین f2 در validation انتخاب و سپس روی test سنجیده شد. میانگین f2 "
              "validation برابر 0.0029 واحد درصد (SD=0.0049) و f2 test برابر 0.4202 واحد درصد "
              "(SD=0.2153) بود؛ پوشش test برابر 0.9019 (SD=0.0015) و اندازهٔ مجموعهٔ test برابر "
              "1.6532 (SD=0.0107) شد. در هر سه seed، f2 validation نزدیک صفر بود، اما روی test "
              "بین 0.2001 و 0.6303 واحد درصد قرار گرفت. برای سه seed متناظر، baseline استاندارد GB "
              "دارای اندازهٔ مجموعهٔ test برابر 1.4982 و شکاف پوشش 2.1877٪ بود؛ APS اندازه را به "
              "1.6532 (حدود 10.3٪ بیشتر) افزایش داد و شکاف را به 0.4202٪ کاهش داد. اختلاف f2 بین "
              "validation و test هشداری دربارهٔ خوش‌بینی انتخاب روی validation است، اما با سه seed "
              "اثبات قطعی overfitting نیست.")
    make_table(doc, [["Seed", "f1 val", "f2 val (%)", "f1 test", "f2 test (%)", "Coverage test"],
                ["1", "1.6401", "0.0086", "1.6416", "0.2001", "0.9003"],
                ["2", "1.6518", "0.0000", "1.6627", "0.6303", "0.9033"],
                ["3", "1.6464", "0.0000", "1.6553", "0.4303", "0.9021"],
                ["Mean (SD)", "1.6461 (0.0059)", "0.0029 (0.0049)", "1.6532 (0.0107)", "0.4202 (0.2153)", "0.9019 (0.0015)"]],
          widths=[1.8, 2.5, 2.8, 2.5, 2.8, 3.0], font_size=8.2)
    caption(doc, "جدول ۷: انتخاب فقط با validation انجام شده؛ test برای ارزیابی نهایی نگه داشته شده است.")
    para(doc, "خروجی هر seed در results_splitfix/adult_gb_aps_front_test.txt و اسکریپت ارزیابی در "
              "experiments/evaluate_adult_gb_aps_test.py ثبت شده است.")
    h2(doc, "۷٫۴ جمع‌بندی گسترش‌ها")
    para(doc, "یافته‌ها وابسته به دیتاست و امتیازند: هیچ طبقه‌بندی از نظر HV در همهٔ سلول‌ها برنده نیست. "
              "APS برای Adult/GB در validation HV بالایی دارد، اما اختلاف بین validation و test و سه "
              "seed محدود، تفسیر آن را محتاطانه می‌کند. نتایج موجود برای ادعای برتری عمومی یا "
              "معناداری تأییدی کافی نیستند.")


def section_limitations(doc):
    h1(doc, "محدودیت‌ها", num=8)
    bullet(doc, "ماتریس کامل ۲×۳ فقط روی Adult و COMPAS اجرا شد؛ در Diabetes تنها سلول tree/hinge با سه seed افزوده شد. Nursery و Random Forest اجرا نشدند.")
    bullet(doc, "بیشتر اجراها با pop=20 و gen=15 انجام شدند. دو اجرای COMPAS با cap=50/200 روی seed=1 هرکدام به‌دلیل patience زودتر متوقف شدند (15 و 25 نسل).")
    bullet(doc, "تعداد seedها بین ۳ تا ۱۰ است؛ آزمون‌های آماری کوچک‌نمونه و p-valueها تعدیل چندگانه نشده‌اند.")
    bullet(doc, "فایل‌های دادهٔ پاک‌سازی‌شدهٔ نویسندگان استفاده شده‌اند و آماده‌سازی خام مستقلاً بازسازی نشده است.")
    bullet(doc, "از pymoo به‌جای پیاده‌سازی اختصاصی نویسندگان استفاده شده است؛ بنابراین تطابق عددی دقیق انتظار نمی‌رود.")
    bullet(doc, "بخشی از تحلیل‌ها روی validation انجام می‌شود؛ انتخاب کمترین f2 روی validation می‌تواند خوش‌بینانه باشد و باید با test جداگانه تفسیر شود.")
    bullet(doc, "نتایج اصلاح‌شده توصیفی‌اند و برای ادعای برتری عمومی یا پوشش شرطی کافی نیستند.")


def section_conclusion(doc):
    h1(doc, "نتیجه‌گیری", num=9)
    para(doc, "پس از اصلاح split، نتایج پروژه بر تقسیم ۴۰/۱۰/۲۵/۲۵ و اجرای دوبارهٔ سلول‌های موجود "
              "استوار است. ماتریس ۲×۳ روی Adult و COMPAS نشان می‌دهد HV به دیتاست و امتیاز وابسته است؛ "
              "یک سلول Diabetes/tree و دو اجرای تک‌seedی COMPAS نیز به‌صورت تکمیلی بررسی شدند. آزمون‌های "
              "آماری به‌دلیل تعداد seed کم صرفاً اکتشافی‌اند. مطالعهٔ Adult/GB/APS نیز نشان داد "
              "f2 نزدیک صفر روی validation دقیقاً به همان مقدار روی test تکرار نمی‌شود. با توجه به "
              "دامنهٔ محدود، بودجهٔ کاهش‌یافته و استفاده از داده‌های پاک‌سازی‌شدهٔ نویسندگان، این "
              "کار باید بازتولید محدود و توصیفی تلقی شود، نه بازتولید کامل یا اثبات برتری قطعی. "
              "ارزش پروژه در شفاف‌کردن مصالحهٔ اندازهٔ مجموعه و شکاف پوشش و بررسی گسترش‌های APS و "
              "تقویت گرادیان در این دامنهٔ محدود است.")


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
    para(doc, "فهرست پیوست‌ها: summary_final.txt و نتایج اصلاح‌شده در results_splitfix/، به‌همراه مخزن کد GitHub.", size=10.5,
         color=(0x55, 0x55, 0x55))


def main():
    make_corrected_hv_figures()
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
