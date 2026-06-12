"""Re-theme the FAI decks in presentations/ to the Swift Solar template look.

Template = template_presentation_slides/20260105_GOAT_Source_exit_part_simulations...
Brand kit extracted from it:
  * Logo (white wordmark + warm wing, for DARK backgrounds): assets/template/swift_solar_logo_white.png
  * Title background (hangar render):                        assets/template/swift_solar_title_bg.png
  * Fonts:  Raleway (headings/branding) ; Open Sans (body)
  * Tagline:        "Efficient, lightweight solar power"
  * Confidentiality:"Proprietary and Confidential. Please do not distribute."
  * Accent: warm (kept from the existing decks, #E84D21 — matches the logo wing)

What this does to a deck (slide size is PRESERVED at 13.33x7.5):
  1. Title slide (slide 0) rebuilt template-style: full-bleed hangar bg, logo,
     tagline, dark scrim + eyebrow/title/subtitle in Raleway, confidentiality bar.
  2. Every other slide: font swap Calibri Light->Raleway, Calibri->Open Sans
     (figures, tables, colours, positions untouched), footer line replaced with a
     DRI / confidentiality line, page numbers restyled.
"""
import sys, os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOGO = os.path.join(ROOT, "assets", "template", "swift_solar_logo_white.png")
BG   = os.path.join(ROOT, "assets", "template", "swift_solar_title_bg.png")

HEAD_FONT = "Raleway"
BODY_FONT = "Open Sans"
ACCENT    = RGBColor(0xE8, 0x4D, 0x21)   # warm brand accent (matches logo wing)
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
GREY      = RGBColor(0x70, 0x70, 0x70)
TAGLINE   = "Efficient, lightweight solar power"
CONF      = "Proprietary and Confidential. Please do not distribute."
FOOTER    = "DRI: Reza Nazari  ·  Swift Solar  ·  Proprietary & Confidential — please do not distribute"

FONT_MAP = {"Calibri Light": HEAD_FONT, "Calibri": BODY_FONT,
            "Calibri Light;": HEAD_FONT}


# --------------------------------------------------------------------------- utils
def set_alpha(shape, opacity_pct):
    """Make a solid-filled shape semi-transparent (opacity 0..100)."""
    spPr = shape._element.spPr
    srgb = spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
    a = srgb.makeelement(qn("a:alpha"), {"val": str(int(opacity_pct * 1000))})
    srgb.append(a)


def iter_runs(shape):
    """Yield every run in a shape, recursing into tables and groups."""
    if shape.shape_type == 6:  # GROUP
        for sub in shape.shapes:
            yield from iter_runs(sub)
        return
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            for run in para.runs:
                yield run
    if shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                for para in cell.text_frame.paragraphs:
                    for run in para.runs:
                        yield run


def remap_fonts(shape):
    for run in iter_runs(shape):
        fn = run.font.name
        is_head = bool(fn) and fn.startswith("Calibri Light")
        if fn in FONT_MAP:
            run.font.name = FONT_MAP[fn]
        elif is_head:
            run.font.name = HEAD_FONT
        elif fn and fn.startswith("Calibri"):
            run.font.name = BODY_FONT
        # Raleway has a larger x-height than Calibri Light; shrink big headings
        # ~13% so two-line titles keep fitting their header bar.
        if is_head and run.font.size and run.font.size.pt >= 20:
            run.font.size = Pt(round(run.font.size.pt * 0.87, 1))


def remove_shape(shape):
    shape._element.getparent().remove(shape._element)


def add_text(slide, left, top, width, height, text, font=BODY_FONT, size=18,
             bold=False, color=WHITE, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = align
    r = p.add_run(); r.text = text
    r.font.name = font; r.font.size = Pt(size); r.font.bold = bold
    r.font.color.rgb = color
    return tb


def add_rect(slide, left, top, width, height, color, opacity=100, shape=MSO_SHAPE.RECTANGLE):
    sp = slide.shapes.add_shape(shape, Inches(left), Inches(top), Inches(width), Inches(height))
    sp.fill.solid(); sp.fill.fore_color.rgb = color
    sp.line.fill.background()
    sp.shadow.inherit = False
    if opacity < 100:
        set_alpha(sp, opacity)
    return sp


# --------------------------------------------------------------------------- title
def grab_title_texts(slide):
    """Pull eyebrow / title / subtitle off the existing title slide by font size."""
    eyebrow = title = subtitle = ""
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        txt = sh.text_frame.text.strip()
        if not txt:
            continue
        runs = [r for para in sh.text_frame.paragraphs for r in para.runs if r.text.strip()]
        if not runs:
            continue
        sz = max((r.font.size.pt for r in runs if r.font.size), default=0)
        if sz >= 30:
            title = txt
        elif 16 <= sz < 30 and not subtitle:
            subtitle = txt
        elif sz < 16 and not eyebrow:
            eyebrow = txt
    return eyebrow, title, subtitle


def rebuild_title(slide, sw_in, sh_in):
    eyebrow, title, subtitle = grab_title_texts(slide)
    if not eyebrow:
        eyebrow = "FAI SERIES"
    for sh in list(slide.shapes):
        remove_shape(sh)
    # full-bleed background (16:9 matches the slide, no distortion)
    slide.shapes.add_picture(BG, 0, 0, Inches(sw_in), Inches(sh_in))
    # logo (white wordmark + warm wing) — width only, aspect preserved
    slide.shapes.add_picture(LOGO, Inches(0.9), Inches(0.6), width=Inches(5.0))
    add_text(slide, 0.95, 1.62, 7.0, 0.4, TAGLINE, font=HEAD_FONT, size=18, color=WHITE)
    # dark scrim for the title block
    add_rect(slide, 0.7, 3.35, 9.7, 2.75, RGBColor(0, 0, 0), opacity=48,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    add_text(slide, 1.05, 3.6, 9.0, 0.4, eyebrow, font=HEAD_FONT, size=14, bold=True, color=ACCENT)
    add_text(slide, 1.05, 4.02, 11.0, 1.5, title, font=HEAD_FONT, size=38, bold=True, color=WHITE)
    add_rect(slide, 1.1, 5.62, 2.2, 0.045, ACCENT)               # accent underline
    if subtitle:
        add_text(slide, 1.05, 5.78, 11.0, 0.5, subtitle, font=HEAD_FONT, size=15, color=WHITE)
    # bottom confidentiality bar
    add_rect(slide, 0, sh_in - 0.5, sw_in, 0.5, RGBColor(0, 0, 0), opacity=55)
    add_text(slide, 0.4, sh_in - 0.42, 12.0, 0.34, CONF, font=BODY_FONT, size=9, color=WHITE)


# --------------------------------------------------------------------------- footer
def restyle_footers(slide, n_total):
    for sh in slide.shapes:
        if not sh.has_text_frame or sh.top is None:
            continue
        if Emu(sh.top).inches < 6.7:
            continue
        txt = sh.text_frame.text.strip()
        is_pagenum = ("/" in txt and txt.replace(" ", "").endswith("/" + str(n_total))) or txt.replace(" ", "").isdigit()
        if is_pagenum:
            for r in iter_runs(sh):
                r.font.name = BODY_FONT
        else:
            # rewrite the old deck-title footer to the DRI / confidentiality line
            tf = sh.text_frame
            for p in list(tf.paragraphs)[1:]:
                p._p.getparent().remove(p._p)
            p0 = tf.paragraphs[0]
            for r in list(p0.runs):
                r._r.getparent().remove(r._r)
            r = p0.add_run(); r.text = FOOTER
            r.font.name = BODY_FONT; r.font.size = Pt(9); r.font.color.rgb = GREY


# --------------------------------------------------------------------------- main
def retheme(in_path, out_path):
    prs = Presentation(in_path)
    sw = Emu(prs.slide_width).inches
    sh = Emu(prs.slide_height).inches
    n = len(prs.slides)
    for i, slide in enumerate(prs.slides):
        if i == 0:
            rebuild_title(slide, sw, sh)
        else:
            for shape in slide.shapes:
                remap_fonts(shape)
            restyle_footers(slide, n)
    prs.save(out_path)
    print(f"saved {out_path}  ({n} slides, {round(sw,2)}x{round(sh,2)} in)")


if __name__ == "__main__":
    inp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else inp
    retheme(inp, out)
