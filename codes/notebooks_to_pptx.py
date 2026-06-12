"""Generate professional PowerPoint decks from each Jupyter notebook in notebooks/.

Polished v2 — major changes vs v1:
  * Markdown tables are rendered as native PowerPoint table objects (v1 dropped them).
  * Paragraphs are split into sentence-level bullets so each bullet is one idea.
  * Section divider slides for executive summaries.
  * Larger fonts and more whitespace; consistent vertical rhythm.
  * Figure captions pulled from the next paragraph after the figure.
  * Block-aware pagination: page breaks fall at block boundaries, not mid-bullet.

Run:    python codes/notebooks_to_pptx.py
Output: presentations/*.pptx
"""
from __future__ import annotations

import base64
import json
import re
from io import BytesIO
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

# -- Layout -----------------------------------------------------------------
PROJECT = Path(__file__).parent.parent
NB_DIR = PROJECT / "notebooks"
OUT_DIR = PROJECT / "presentations"
ASSETS = PROJECT / "assets"
LOGO_PATH = ASSETS / "swift_solar_logo.png"        # white text — for dark backgrounds
LOGO_DARK_PATH = ASSETS / "swift_solar_logo_dark.png"  # black text — for light backgrounds
OUT_DIR.mkdir(exist_ok=True)

# When True and LOGO_PATH exists, emit `<stem>_with_logo.pptx` alongside the
# original. The original files stay untouched.
BRANDED_SUFFIX = "_with_logo"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
TITLE_BAR_H = Inches(1.0)

# -- Palette ----------------------------------------------------------------
NAVY = RGBColor(0x1F, 0x36, 0x6E)
NAVY_LIGHT = RGBColor(0x33, 0x52, 0x8F)
ORANGE = RGBColor(0xE8, 0x4D, 0x21)
DARK = RGBColor(0x2A, 0x2A, 0x2A)
GRAY_MID = RGBColor(0x70, 0x70, 0x70)
GRAY_LIGHT = RGBColor(0xE5, 0xE5, 0xE5)
ROW_ALT = RGBColor(0xF3, 0xF5, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

# -- Markdown helpers -------------------------------------------------------

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MD_BOLD_RE = re.compile(r"\*\*\*?([^*]+?)\*\*\*?")
_MD_ITAL_RE = re.compile(r"\*([^*]+?)\*")
_MD_CODE_RE = re.compile(r"`([^`]+?)`")
_MD_INLINE_MATH_RE = re.compile(r"\$([^$\n]+?)\$")

# LaTeX → Unicode substitutions (used for inline $...$ math)
_GREEK = {
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η",
    r"\theta": "θ", r"\iota": "ι", r"\kappa": "κ", r"\lambda": "λ",
    r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ", r"\pi": "π", r"\rho": "ρ",
    r"\sigma": "σ", r"\tau": "τ", r"\upsilon": "υ", r"\phi": "φ",
    r"\chi": "χ", r"\psi": "ψ", r"\omega": "ω",
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
    r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Phi": "Φ", r"\Psi": "Ψ",
    r"\Omega": "Ω",
}
_OPS = {
    r"\approx": "≈", r"\sim": "~", r"\geq": "≥", r"\leq": "≤",
    r"\neq": "≠", r"\times": "×", r"\cdot": "·", r"\pm": "±",
    r"\Rightarrow": "⇒", r"\Longrightarrow": "⟹",
    r"\rightarrow": "→", r"\to": "→", r"\leftarrow": "←",
    r"\propto": "∝", r"\infty": "∞", r"\partial": "∂",
}
_SUB_MAP = {"0":"₀","1":"₁","2":"₂","3":"₃","4":"₄","5":"₅","6":"₆",
            "7":"₇","8":"₈","9":"₉","+":"₊","-":"₋","=":"₌","(":"₍",")":"₎"}
_SUP_MAP = {"0":"⁰","1":"¹","2":"²","3":"³","4":"⁴","5":"⁵","6":"⁶",
            "7":"⁷","8":"⁸","9":"⁹","+":"⁺","-":"⁻","=":"⁼","(":"⁽",")":"⁾"}


def latex_to_unicode(latex: str) -> str:
    """Best-effort plain-text rendering of a small LaTeX expression.

    Used for inline math inside bullet text where embedding an image isn't
    feasible. Block-level equations go through the matplotlib renderer.
    """
    s = latex
    # \frac{a}{b} → (a)/(b)
    s = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"(\1)/(\2)", s)
    # \sqrt{x} → √(x), \sqrt x → √x
    s = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"√(\1)", s)
    s = re.sub(r"\\sqrt\s+(\S)", r"√\1", s)
    # Subscripts: _{abc} → ₐ_b_c (via _SUB_MAP), _x → ₓ
    def _sub_repl(m):
        chars = m.group(1) if m.group(1) is not None else m.group(2)
        out = []
        for c in chars:
            out.append(_SUB_MAP.get(c, "_" + c))
        return "".join(out)
    s = re.sub(r"_\{([^{}]+)\}|_(\w)", _sub_repl, s)
    # Superscripts
    def _sup_repl(m):
        chars = m.group(1) if m.group(1) is not None else m.group(2)
        out = []
        for c in chars:
            out.append(_SUP_MAP.get(c, "^" + c))
        return "".join(out)
    s = re.sub(r"\^\{([^{}]+)\}|\^(\w)", _sup_repl, s)
    # Greek letters
    for k, v in _GREEK.items():
        s = s.replace(k, v)
    # Operators
    for k, v in _OPS.items():
        s = s.replace(k, v)
    # \mathrm, \text, \mathbf — strip the wrapper, keep content
    s = re.sub(r"\\(mathrm|text|mathbf|mathit|mathsf|mathtt|operatorname)\s*\{([^{}]*)\}", r"\2", s)
    # Spacing commands
    s = (s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\:", " ")
           .replace(r"\!", "").replace(r"\ ", " ")
           .replace(r"\quad", "  ").replace(r"\qquad", "    "))
    # Drop any remaining \word commands
    s = re.sub(r"\\([a-zA-Z]+)\s*", r"\1 ", s)
    # Trim stray braces
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def clean_text(text: str) -> str:
    """Strip markdown formatting; collapse whitespace."""
    t = _MD_LINK_RE.sub(r"\1", text)
    t = _MD_BOLD_RE.sub(r"\1", t)
    t = _MD_ITAL_RE.sub(r"\1", t)
    t = _MD_CODE_RE.sub(r"\1", t)
    # Render inline $...$ math to Unicode
    t = _MD_INLINE_MATH_RE.sub(lambda m: latex_to_unicode(m.group(1)), t)
    return re.sub(r"\s+", " ", t).strip()


# -- Block-level math rendering via matplotlib mathtext --------------------

_MATH_CACHE = {}


def render_math_to_png(latex: str, fontsize=26):
    """Render a block-level LaTeX expression to a transparent PNG.

    Preference order:
      1. A *real* LaTeX engine (MiKTeX latex -> dvipng) via `_latex_render` — this
         handles \\xrightarrow, \\text, \\begin{aligned}, multi-line $$...$$, etc.
      2. matplotlib mathtext (normalised) — for environments without LaTeX.
      3. mathtext of the unicode-ified fallback text.
    Caches results to avoid re-rendering the same expression."""
    if latex in _MATH_CACHE:
        return _MATH_CACHE[latex]

    # 1) Real LaTeX engine (best fidelity)
    try:
        from _latex_render import render_latex_png, available as _latex_available
    except Exception:
        try:
            from codes._latex_render import render_latex_png, available as _latex_available  # type: ignore
        except Exception:
            render_latex_png = None
            _latex_available = lambda: False
    if render_latex_png is not None and _latex_available():
        data = render_latex_png(latex, dpi=220)
        if data:
            _MATH_CACHE[latex] = data
            return data

    # Normalise mathtext-unfriendly tokens
    src = latex
    src = src.replace(r"\qquad", r"\quad\quad")
    src = src.replace(r"\Longrightarrow", r"\Rightarrow")
    src = src.replace(r"\text", r"\mathrm")
    src = src.replace(r"\;", r"\,").replace(r"\!", "")
    expr = "$" + src.strip().strip("$") + "$"

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from io import BytesIO

        fig = plt.figure(figsize=(8, 1.6), dpi=200)
        fig.patch.set_alpha(0.0)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")
        ax.text(0.5, 0.5, expr, ha="center", va="center", fontsize=fontsize,
                color="#2A2A2A")
        buf = BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight",
                    pad_inches=0.05, transparent=True)
        plt.close(fig)
        data = buf.getvalue()
        _MATH_CACHE[latex] = data
        return data
    except Exception as exc:
        # Mathtext can't parse — fall back to text-rendered version
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from io import BytesIO
            fallback = latex_to_unicode(latex)
            fig = plt.figure(figsize=(10, 1.2), dpi=200)
            fig.patch.set_alpha(0.0)
            ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
            ax.text(0.5, 0.5, fallback, ha="center", va="center",
                    fontsize=fontsize, color="#2A2A2A")
            buf = BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight",
                        pad_inches=0.05, transparent=True)
            plt.close(fig)
            data = buf.getvalue()
            _MATH_CACHE[latex] = data
            return data
        except Exception:
            return None


# -- Block-aware notebook parser -------------------------------------------

def parse_md_table(lines):
    """Return list-of-lists from markdown table lines, or None if not a real table."""
    rows = []
    for line in lines:
        if re.match(r"^\s*\|?[\s\-:|]+\|?\s*$", line):
            continue  # alignment row
        # Trim leading/trailing pipes, split on remaining pipes
        body = line.strip()
        if body.startswith("|"):
            body = body[1:]
        if body.endswith("|"):
            body = body[:-1]
        cells = [clean_text(c) for c in body.split("|")]
        if any(c for c in cells):
            rows.append(cells)
    if len(rows) < 2:
        return None
    # Normalise column count
    n_cols = max(len(r) for r in rows)
    for r in rows:
        while len(r) < n_cols:
            r.append("")
    return rows


def parse_markdown_blocks(src):
    """Parse a markdown string into typed blocks.

    Block types:
      ("header", level, text)
      ("paragraph", text)
      ("bullets", [(indent, text), ...])
      ("numbered", [text, ...])
      ("table", [[cell, ...], ...])    # first row is header
      ("quote", text)
    """
    blocks = []
    lines = src.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()

        # Heading
        m = re.match(r"^(#+)\s+(.+)", line)
        if m:
            blocks.append(("header", len(m.group(1)), clean_text(m.group(2))))
            i += 1
            continue

        # Block math: $$ ... $$
        if stripped.startswith("$$"):
            # Same-line form: $$expr$$
            m_inline = re.match(r"^\s*\$\$\s*(.+?)\s*\$\$\s*$", line)
            if m_inline:
                blocks.append(("math", m_inline.group(1)))
                i += 1
                continue
            # Multi-line form: $$ on its own line, content, closing $$
            math_lines = []
            after_open = stripped[2:]  # text on the opening line after $$
            if after_open:
                math_lines.append(after_open)
            i += 1
            while i < len(lines) and "$$" not in lines[i]:
                math_lines.append(lines[i])
                i += 1
            if i < len(lines):
                # Closing line — capture text before the $$
                before_close = lines[i].split("$$")[0]
                if before_close.strip():
                    math_lines.append(before_close)
                i += 1
            expr = "\n".join(math_lines).strip()
            if expr:
                blocks.append(("math", expr))
            continue

        # Table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s\-:|]+\|?\s*$", lines[i + 1]):
            tbl_lines = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                tbl_lines.append(lines[i])
                i += 1
            tbl = parse_md_table(tbl_lines)
            if tbl:
                blocks.append(("table", tbl))
            continue

        # Code fence — skip entirely
        if stripped.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("```"):
                i += 1
            if i < len(lines):
                i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote_lines.append(lines[i].lstrip()[1:].strip())
                i += 1
            blocks.append(("quote", clean_text(" ".join(quote_lines))))
            continue

        # Bulleted list
        if re.match(r"^\s*[-*]\s+\S", line):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+\S", lines[i]):
                indent = (len(lines[i]) - len(lines[i].lstrip())) // 2
                content = lines[i].lstrip()[2:].strip()
                items.append((indent, clean_text(content)))
                i += 1
            blocks.append(("bullets", items))
            continue

        # Numbered list
        if re.match(r"^\s*\d+\.\s+\S", line):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+\S", lines[i]):
                content = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(clean_text(content))
                i += 1
            blocks.append(("numbered", items))
            continue

        # HR
        if re.match(r"^\s*---+\s*$", line):
            i += 1
            continue

        # Image / HTML
        if stripped.startswith("![") or stripped.startswith("<"):
            i += 1
            continue

        # Blank line
        if not stripped:
            i += 1
            continue

        # Plain paragraph — collect until blank line or new block
        para = [stripped]
        i += 1
        while i < len(lines):
            nl = lines[i]
            if not nl.strip():
                break
            if re.match(r"^(#+)\s|^\s*[-*]\s|^\s*\d+\.\s|^```|^\s*\|", nl):
                break
            para.append(nl.strip())
            i += 1
        text = clean_text(" ".join(para))
        if text:
            blocks.append(("paragraph", text))
    return blocks


def parse_notebook(path: Path):
    """Walk a notebook. Return (deck_title, [{title, blocks, figures}, ...])."""
    nb = json.loads(path.read_text(encoding="utf-8"))
    deck_title = path.stem.replace("_", " ")
    deck_title_found = False
    sections = []
    cur = None

    for cell in nb["cells"]:
        src = "".join(cell["source"]) if isinstance(cell["source"], list) else cell["source"]

        if cell["cell_type"] == "markdown":
            blocks = parse_markdown_blocks(src)
            for blk in blocks:
                if blk[0] == "header":
                    level, head = blk[1], blk[2]
                    if level == 1:
                        is_banner = ("Nazari" in head) or ("Swift Solar" in head and "/" in head)
                        if is_banner:
                            continue  # skip banner H1 entirely
                        if not deck_title_found:
                            deck_title = head
                            deck_title_found = True
                        # H1 doesn't create its own section — H2s drive sections.
                        # Content between an H1 and the first H2 falls into a synthetic "Overview".
                    elif level == 2:
                        if cur is not None:
                            sections.append(cur)
                        cur = {"title": head, "blocks": [], "figures": [], "captions": []}
                    elif cur is not None:
                        # Treat 3rd-level headers as in-block sub-section markers
                        cur["blocks"].append(("subhead", head))
                else:
                    if cur is None:
                        # Lazy synthetic section for content that arrived before any H2
                        cur = {"title": "Overview", "blocks": [], "figures": [], "captions": []}
                    cur["blocks"].append(blk)
        elif cell["cell_type"] == "code":
            for out in cell.get("outputs", []):
                data = out.get("data", {})
                if "image/png" in data and cur is not None:
                    img_bytes = base64.b64decode(data["image/png"])
                    cur["figures"].append(img_bytes)
                    # Caption = first paragraph after this figure in the current section
                    # We'll fill it in later by scanning forward (simple heuristic below)
                    cur["captions"].append(None)

    if cur is not None:
        sections.append(cur)

    # Fill in figure captions: for each figure, find the next paragraph block in
    # the same section that starts with "Reading the plot", "Take-away", or similar.
    for s in sections:
        if not s["figures"]:
            continue
        # Collect paragraphs/quotes from the blocks
        para_texts = [blk[1] for blk in s["blocks"] if blk[0] in ("paragraph", "quote")]
        for i, fig in enumerate(s["figures"]):
            cap = None
            for p in para_texts:
                low = p.lower()
                if any(low.startswith(k) for k in ("reading", "take-away", "takeaway", "take away", "subtle", "implication", "read-out")):
                    cap = p[:160]
                    break
            s["captions"][i] = cap

    return deck_title, sections


# -- Bullet generation from blocks -----------------------------------------

_SENTENCE_SPLIT_RE = re.compile(
    r"(?<=[.!?])\s+(?=[A-Z\"'(\[])"
)


def split_sentences(text):
    """Conservative sentence splitter — avoids splitting on abbreviations."""
    if len(text) < 120:
        return [text]
    parts = _SENTENCE_SPLIT_RE.split(text)
    # Don't over-fragment: merge very short trailing sentences back
    merged = []
    for p in parts:
        if merged and len(merged[-1]) < 50:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p.strip())
    return [s for s in merged if s]


def blocks_to_bullets(blocks, split_paragraphs=True):
    """Convert non-table content blocks into a list of (level, text, style) tuples.

    style: 'normal', 'subhead', 'quote'
    level: integer indent (0, 1, ...)
    When split_paragraphs is False, each paragraph becomes a single bullet
    (used for reference sections so each citation stays on one line).
    """
    items = []
    for blk in blocks:
        t = blk[0]
        if t == "subhead":
            items.append((0, blk[1], "subhead"))
        elif t == "paragraph":
            if split_paragraphs:
                for s in split_sentences(blk[1]):
                    items.append((0, s, "normal"))
            else:
                items.append((0, blk[1], "normal"))
        elif t == "quote":
            items.append((0, blk[1], "quote"))
        elif t == "bullets":
            for indent, text in blk[1]:
                items.append((min(indent, 1), text, "normal"))
        elif t == "numbered":
            for j, text in enumerate(blk[1], start=1):
                items.append((0, f"{j}. {text}", "normal"))
    return items


def truncate(text, n=240):
    if len(text) <= n:
        return text
    return text[: n - 1].rstrip() + "…"


# -- Slide rendering primitives --------------------------------------------

def _bg_solid(slide, color):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    bg.line.fill.background()
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    bg.shadow.inherit = False
    return bg


def _add_title_bar(slide, text, subtitle=None):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, TITLE_BAR_H)
    bar.line.fill.background()
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.shadow.inherit = False
    tf = bar.text_frame
    tf.margin_left = Inches(0.55)
    tf.margin_right = Inches(0.55)
    tf.margin_top = Inches(0.15)
    tf.margin_bottom = Inches(0.10)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = truncate(text, 110)
    r.font.name = "Calibri Light"
    r.font.size = Pt(28)
    r.font.bold = True
    r.font.color.rgb = WHITE
    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.LEFT
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = "Calibri Light"
        r2.font.size = Pt(14)
        r2.font.italic = True
        r2.font.color.rgb = RGBColor(0xC8, 0xD4, 0xEA)
    # Orange accent under the title bar
    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                     0, TITLE_BAR_H, Inches(2.5), Inches(0.06))
    accent.line.fill.background()
    accent.fill.solid()
    accent.fill.fore_color.rgb = ORANGE
    accent.shadow.inherit = False


def _add_logo(slide, left, top, width, dark_bg=True):
    """Place the Swift Solar logo on the slide.

    dark_bg=True   → white-text variant (use against navy / dark backgrounds)
    dark_bg=False  → black-text variant (use against light/white backgrounds)
    """
    src = LOGO_PATH if dark_bg else LOGO_DARK_PATH
    if not src.exists():
        return
    slide.shapes.add_picture(str(src), left, top, width=width)


def _add_footer(slide, deck_label, num, total, with_logo=False, dark_bg=False):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                  0, SLIDE_H - Inches(0.32),
                                  SLIDE_W, Inches(0.32))
    bar.line.fill.background()
    bar.fill.solid()
    bar.fill.fore_color.rgb = GRAY_LIGHT
    bar.shadow.inherit = False
    tf = bar.text_frame
    tf.margin_left = Inches(0.55)
    tf.margin_right = Inches(0.55)
    tf.margin_top = Inches(0.04); tf.margin_bottom = Inches(0.04)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = truncate(deck_label, 90)
    r.font.name = "Calibri"; r.font.size = Pt(10); r.font.color.rgb = GRAY_MID
    # Page number on the right
    tb = slide.shapes.add_textbox(SLIDE_W - Inches(1.2), SLIDE_H - Inches(0.30),
                                   Inches(1.0), Inches(0.27))
    tb.fill.background(); tb.line.fill.background()
    p2 = tb.text_frame.paragraphs[0]
    p2.alignment = PP_ALIGN.RIGHT
    r2 = p2.add_run()
    r2.text = f"{num} / {total}"
    r2.font.name = "Calibri"; r2.font.size = Pt(10); r2.font.color.rgb = GRAY_MID
    # Brand logo just above the footer bar, bottom-right corner. Pick the
    # variant that contrasts with the area the logo sits on — which is the
    # main slide body, NOT the footer bar.
    if with_logo:
        logo_w = Inches(1.1)
        logo_top = SLIDE_H - Inches(0.32) - Inches(0.55)
        logo_left = SLIDE_W - logo_w - Inches(0.35)
        _add_logo(slide, logo_left, logo_top, logo_w, dark_bg=dark_bg)


def add_title_slide(prs, deck_title, banner_lines, kicker="FAI series",
                    with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg_solid(slide, NAVY)

    # Big orange accent stripe (vertical, left side)
    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                     0, 0, Inches(0.45), SLIDE_H)
    stripe.line.fill.background()
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = ORANGE
    stripe.shadow.inherit = False

    # Kicker / series label
    tb_k = slide.shapes.add_textbox(Inches(1.2), Inches(1.4), Inches(11.5), Inches(0.6))
    tb_k.fill.background(); tb_k.line.fill.background()
    pk = tb_k.text_frame.paragraphs[0]
    pk.alignment = PP_ALIGN.LEFT
    rk = pk.add_run()
    rk.text = kicker.upper()
    rk.font.name = "Calibri"
    rk.font.size = Pt(14)
    rk.font.bold = True
    rk.font.color.rgb = ORANGE
    # Letter-spacing fake — append extra spaces (PowerPoint doesn't have letter-spacing on this API)

    # Title
    tb = slide.shapes.add_textbox(Inches(1.2), Inches(2.1), Inches(11.5), Inches(3.0))
    tb.fill.background(); tb.line.fill.background()
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = deck_title
    r.font.name = "Calibri Light"
    r.font.size = Pt(40)
    r.font.bold = True
    r.font.color.rgb = WHITE

    # Banner (Reza Nazari etc.)
    tb2 = slide.shapes.add_textbox(Inches(1.2), Inches(5.6), Inches(11.5), Inches(1.5))
    tb2.fill.background(); tb2.line.fill.background()
    tf2 = tb2.text_frame
    for i, line in enumerate(banner_lines):
        p = tf2.paragraphs[0] if i == 0 else tf2.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = line
        r.font.name = "Calibri Light"
        r.font.size = Pt(18) if i == 0 else Pt(14)
        r.font.color.rgb = WHITE if i == 0 else RGBColor(0xC8, 0xD4, 0xEA)

    # Brand logo on the title slide — larger, bottom-right
    if with_logo and LOGO_PATH.exists():
        logo_w = Inches(2.4)
        # Position bottom-right above the slide edge
        _add_logo(slide, SLIDE_W - logo_w - Inches(0.7),
                  SLIDE_H - Inches(1.3), logo_w)


def add_outline_slide(prs, section_titles, deck_label, num, total,
                     with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_title_bar(slide, "Outline")
    tb = slide.shapes.add_textbox(Inches(0.9), Inches(1.5),
                                   Inches(11.5), Inches(5.4))
    tb.fill.background(); tb.line.fill.background()
    tf = tb.text_frame; tf.word_wrap = True
    n = len(section_titles)
    body_size = Pt(20) if n <= 8 else Pt(16)
    spacing = Pt(10) if n <= 8 else Pt(6)
    for i, sec_title in enumerate(section_titles):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = spacing
        rn = p.add_run()
        rn.text = f"{i+1:>2}.  "
        rn.font.name = "Calibri"
        rn.font.size = body_size
        rn.font.bold = True
        rn.font.color.rgb = ORANGE
        rt = p.add_run()
        rt.text = sec_title
        rt.font.name = "Calibri"
        rt.font.size = body_size
        rt.font.color.rgb = DARK
    _add_footer(slide, deck_label, num, total, with_logo=with_logo)


def add_section_divider(prs, section_title, deck_label, num, total,
                       with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _bg_solid(slide, NAVY_LIGHT)

    stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                     Inches(1.2), Inches(3.0), Inches(2.5), Inches(0.06))
    stripe.line.fill.background()
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = ORANGE
    stripe.shadow.inherit = False

    tb = slide.shapes.add_textbox(Inches(1.2), Inches(3.2), Inches(10.9), Inches(2.6))
    tb.fill.background(); tb.line.fill.background()
    tf = tb.text_frame
    tf.word_wrap = True          # long section titles wrap instead of clipping
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = section_title
    r.font.name = "Calibri Light"
    # Shrink the headline a notch for long titles so two lines stay on-slide.
    r.font.size = Pt(40 if len(section_title) <= 38 else 32)
    r.font.bold = True
    r.font.color.rgb = WHITE
    # Section divider has a NAVY_LIGHT background behind the logo — use the
    # white-text variant so the wordmark stays visible.
    _add_footer(slide, deck_label, num, total, with_logo=with_logo, dark_bg=True)


def _add_bullets(text_frame, items, body_size=Pt(16), heading_size=Pt(20)):
    """Render bullet items (level, text, style) into a text_frame."""
    for i, (level, text, style) in enumerate(items):
        p = text_frame.paragraphs[0] if i == 0 else text_frame.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(6)
        if style == "subhead":
            r = p.add_run()
            r.text = text
            r.font.name = "Calibri"; r.font.size = heading_size; r.font.bold = True
            r.font.color.rgb = NAVY
        elif style == "quote":
            r = p.add_run()
            r.text = "“" + text + "”"
            r.font.name = "Calibri"; r.font.size = body_size; r.font.italic = True
            r.font.color.rgb = GRAY_MID
        else:
            r = p.add_run()
            bullet_char = "• " if level == 0 else "  – "
            r.text = bullet_char + truncate(text, 280)
            r.font.name = "Calibri"; r.font.size = body_size; r.font.color.rgb = DARK


def add_content_slide(prs, section_title, items, deck_label, num, total,
                     page_idx=1, page_total=1, with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    subtitle = None if page_total == 1 else f"part {page_idx} of {page_total}"
    _add_title_bar(slide, section_title, subtitle=subtitle)

    tb = slide.shapes.add_textbox(Inches(0.7), Inches(1.40),
                                   Inches(12), Inches(5.6))
    tb.fill.background(); tb.line.fill.background()
    tf = tb.text_frame; tf.word_wrap = True

    # Auto-size body to total content
    total_chars = sum(len(t) for _, t, _ in items)
    if total_chars > 1100 or len(items) > 7:
        body_size = Pt(14); heading_size = Pt(17)
    elif total_chars > 700 or len(items) > 5:
        body_size = Pt(15); heading_size = Pt(18)
    else:
        body_size = Pt(17); heading_size = Pt(20)
    _add_bullets(tf, items, body_size=body_size, heading_size=heading_size)
    _add_footer(slide, deck_label, num, total, with_logo=with_logo)


# -- Table pagination -------------------------------------------------------
# A wide multi-column table whose cells hold paragraphs grows taller than the
# slide (PowerPoint auto-expands rows to fit text). We therefore estimate each
# row's rendered height and split the data rows across as many slides as needed,
# repeating the header row on every page so each fragment is self-contained.

TABLE_TOP_IN = 1.5
TABLE_W_IN = 12.333          # SLIDE_W (13.333") minus 0.5" margins each side
TABLE_AVAIL_H_IN = 5.3       # table top -> just above the footer / logo


def _table_cell_pt(rows, n_cols):
    """Body font size (pt) for a table, from its content density."""
    n_rows = len(rows)
    max_cell_len = max(len(r[c]) for r in rows for c in range(min(len(r), n_cols)))
    avg_cell_len = sum(len(r[c]) for r in rows
                       for c in range(min(len(r), n_cols))) / max(1, n_rows * n_cols)
    if max_cell_len > 70 or avg_cell_len > 30 or n_cols > 5:
        return 9
    if max_cell_len > 45 or n_cols > 4:
        return 10
    return 12


def _row_height_in(row, n_cols, col_w_in, cell_pt):
    """Estimate a row's rendered height (inches) when its cells word-wrap."""
    usable = max(0.2, col_w_in - 0.18)                 # minus L/R cell margins
    chars_per_line = max(4, int(usable / (cell_pt * 0.0068)))
    lines = 1
    for c in range(n_cols):
        txt = row[c] if c < len(row) else ""
        lines = max(lines, -(-len(txt) // chars_per_line))   # ceil division
    return lines * (cell_pt * 1.2 / 72.0) + 0.09           # + top/bottom margin


def chunk_table_rows(rows, n_cols=None, avail_h_in=TABLE_AVAIL_H_IN):
    """Split a markdown table (rows[0] = header) into pages that each fit a slide,
    repeating the header on every page. Returns a list of row-lists."""
    if len(rows) <= 1:
        return [rows]
    if n_cols is None:
        n_cols = max(len(r) for r in rows)
    col_w_in = TABLE_W_IN / n_cols
    cell_pt = _table_cell_pt(rows, n_cols)
    header = rows[0]
    head_h = _row_height_in(header, n_cols, col_w_in, cell_pt + 1) + 0.04
    pages, cur, cur_h = [], [], head_h
    for r in rows[1:]:
        rh = _row_height_in(r, n_cols, col_w_in, cell_pt)
        if cur and cur_h + rh > avail_h_in:
            pages.append([header] + cur)
            cur, cur_h = [], head_h
        cur.append(r)
        cur_h += rh
    if cur:
        pages.append([header] + cur)
    return pages or [rows]


def add_table_slide(prs, section_title, rows, deck_label, num, total,
                    page_idx=1, page_total=1, with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    subtitle = "table" if page_total == 1 else f"table {page_idx} of {page_total}"
    _add_title_bar(slide, section_title, subtitle=subtitle)

    n_rows = len(rows)
    n_cols = max(len(r) for r in rows)
    tbl_top = Inches(1.5)
    tbl_left = Inches(0.5)
    tbl_w = SLIDE_W - Inches(1.0)
    tbl_h_max = SLIDE_H - tbl_top - Inches(0.6)
    # Estimate row height; cap so the table fits
    row_h_est = min(int(tbl_h_max / n_rows), Inches(0.55))
    tbl_h = row_h_est * n_rows

    tbl_shape = slide.shapes.add_table(n_rows, n_cols, tbl_left, tbl_top, tbl_w, tbl_h)
    tbl = tbl_shape.table

    # Column widths — uniform unless first column has obvious long text
    col_w = int(tbl_w / n_cols)
    for c in range(n_cols):
        tbl.columns[c].width = col_w

    # Pick body font size based on cell content length (shared with the paginator)
    cell_size = Pt(_table_cell_pt(rows, n_cols))
    header_size = Pt(cell_size.pt + 1)

    for r_idx, row in enumerate(rows):
        for c_idx in range(n_cols):
            cell = tbl.cell(r_idx, c_idx)
            cell.text = row[c_idx] if c_idx < len(row) else ""
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT
                for r in p.runs:
                    r.font.name = "Calibri"
                    r.font.size = header_size if r_idx == 0 else cell_size
                    if r_idx == 0:
                        r.font.bold = True
                        r.font.color.rgb = WHITE
                    else:
                        r.font.color.rgb = DARK
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = NAVY
            elif r_idx % 2 == 1:
                cell.fill.fore_color.rgb = ROW_ALT
            else:
                cell.fill.fore_color.rgb = WHITE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)

    _add_footer(slide, deck_label, num, total, with_logo=with_logo)


def add_equation_slide(prs, section_title, latex_source, deck_label, num, total,
                       with_logo=False):
    """Render one block-level equation as a centered image slide."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_title_bar(slide, section_title, subtitle="equation")

    img_bytes = render_math_to_png(latex_source, fontsize=30)
    if img_bytes is None:
        # Last-resort: dump the cleaned LaTeX as plain text
        tb = slide.shapes.add_textbox(Inches(1.0), Inches(3.0), Inches(11.3), Inches(2))
        tb.fill.background(); tb.line.fill.background()
        p = tb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = latex_to_unicode(latex_source)
        r.font.name = "Cambria Math"
        r.font.size = Pt(20)
        r.font.color.rgb = DARK
    else:
        from io import BytesIO
        img_stream = BytesIO(img_bytes)
        pic = slide.shapes.add_picture(img_stream,
                                        Inches(1.0), Inches(2.5),
                                        width=Inches(11.0))
        if pic.height > Inches(3.5):
            scale = Inches(3.5) / pic.height
            pic.height = int(pic.height * scale)
            pic.width = int(pic.width * scale)
        pic.left = int((SLIDE_W - pic.width) / 2)
        pic.top = int((SLIDE_H - pic.height) / 2 + Inches(0.3))

    _add_footer(slide, deck_label, num, total, with_logo=with_logo)


def add_figure_slide(prs, section_title, img_bytes, deck_label, num, total,
                    caption=None, fig_idx=1, fig_total=1, with_logo=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    subtitle = "figure" if fig_total == 1 else f"figure {fig_idx} of {fig_total}"
    _add_title_bar(slide, section_title, subtitle=subtitle)

    img_stream = BytesIO(img_bytes)
    pic = slide.shapes.add_picture(img_stream,
                                    Inches(1.0), Inches(1.5),
                                    width=Inches(11.0))
    max_height = Inches(5.2) if caption else Inches(5.4)
    if pic.height > max_height:
        scale = max_height / pic.height
        pic.height = int(pic.height * scale)
        pic.width = int(pic.width * scale)
    pic.left = int((SLIDE_W - pic.width) / 2)

    if caption:
        cap_top = pic.top + pic.height + Inches(0.1)
        tb = slide.shapes.add_textbox(Inches(1.0), cap_top, Inches(11.3), Inches(0.6))
        tb.fill.background(); tb.line.fill.background()
        p = tb.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = truncate(caption, 180)
        r.font.name = "Calibri"; r.font.italic = True
        r.font.size = Pt(12); r.font.color.rgb = GRAY_MID

    _add_footer(slide, deck_label, num, total, with_logo=with_logo)


# -- Section rendering ------------------------------------------------------

# Section title heuristics for emphasis (divider slide before content)
DIVIDER_KEYWORDS = ("executive summary", "headline", "background",
                    "summary", "take-away", "conclusion", "recommendation")


def section_should_divide(title):
    low = title.lower()
    return any(k in low for k in DIVIDER_KEYWORDS)


def chunk_items_for_pages(items, target_chars_per_page=1100, max_items=8):
    """Group bullet items into pages, breaking only at subheads when possible."""
    pages = []
    cur = []
    cur_chars = 0
    for item in items:
        level, text, style = item
        cur.append(item)
        cur_chars += len(text)
        if cur_chars >= target_chars_per_page and style != "subhead":
            pages.append(cur)
            cur = []
            cur_chars = 0
        elif len(cur) >= max_items:
            pages.append(cur)
            cur = []
            cur_chars = 0
    if cur:
        pages.append(cur)
    return pages or [[]]


def merge_reference_continuations(items):
    """Each citation in a reference list often spans multiple paragraphs
    (title, DOI/URL, descriptive caption). Merge them so each citation is
    one bullet."""
    merged = []
    cit_start = re.compile(r"^\d+\.\s")
    for level, text, style in items:
        if style == "subhead":
            merged.append((level, text, style))
            continue
        if cit_start.match(text):
            merged.append((level, text, style))
        else:
            # Continuation — append to previous citation if it exists
            if merged and merged[-1][2] == "normal" and cit_start.match(merged[-1][1]):
                old = merged[-1]
                merged[-1] = (old[0], old[1] + "  —  " + text, old[2])
            else:
                merged.append((level, text, style))
    return merged


def chunk_references(items, items_per_page=8):
    """Dense pagination for reference lists — fit more refs per slide."""
    items = merge_reference_continuations(items)
    pages = []
    for i in range(0, len(items), items_per_page):
        pages.append(items[i:i + items_per_page])
    return pages or [[]]


def split_into_table_and_text_runs(blocks):
    """Split section blocks into a list of (kind, content) runs preserving order.

    kind: 'text' (non-table/non-math blocks), 'table', or 'math'.
    """
    runs = []
    cur_text = []
    for blk in blocks:
        if blk[0] == "table":
            if cur_text:
                runs.append(("text", cur_text))
                cur_text = []
            runs.append(("table", blk[1]))
        elif blk[0] == "math":
            if cur_text:
                runs.append(("text", cur_text))
                cur_text = []
            runs.append(("math", blk[1]))
        else:
            cur_text.append(blk)
    if cur_text:
        runs.append(("text", cur_text))
    return runs


# -- Driver -----------------------------------------------------------------

BANNER = ["Reza Nazari    |    Swift Solar    |    May 2026",
          "FAI sublimation kinetics & decomposition catalysis"]


def count_total_slides(sections):
    n = 2  # title + outline
    for s in sections:
        if section_should_divide(s["title"]):
            n += 1
        is_ref_section = "reference" in s["title"].lower()
        runs = split_into_table_and_text_runs(s["blocks"])
        for kind, content in runs:
            if kind == "text":
                items = blocks_to_bullets(content, split_paragraphs=not is_ref_section)
                if items:
                    pages = chunk_references(items, 6) if is_ref_section else chunk_items_for_pages(items)
                    n += len(pages)
            elif kind == "table":
                n += len(chunk_table_rows(content))
            elif kind == "math":
                n += 1
        n += len(s["figures"])
    return n


def build_deck(nb_path, out_path, with_logo=False):
    deck_title, sections = parse_notebook(nb_path)
    if not sections:
        print(f"  {nb_path.name}: no sections found, skipping")
        return

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    deck_label = truncate(deck_title, 80)
    total = count_total_slides(sections)
    page = 1

    add_title_slide(prs, deck_title, BANNER, with_logo=with_logo)
    page += 1

    section_titles = [s["title"] for s in sections]
    add_outline_slide(prs, section_titles, deck_label, page, total,
                      with_logo=with_logo)
    page += 1

    for s in sections:
        if section_should_divide(s["title"]):
            add_section_divider(prs, s["title"], deck_label, page, total,
                                with_logo=with_logo)
            page += 1

        is_ref_section = "reference" in s["title"].lower()
        runs = split_into_table_and_text_runs(s["blocks"])
        for kind, content in runs:
            if kind == "text":
                items = blocks_to_bullets(content, split_paragraphs=not is_ref_section)
                if not items:
                    continue
                if is_ref_section:
                    pages = chunk_references(items, items_per_page=6)
                else:
                    pages = chunk_items_for_pages(items)
                for i, chunk in enumerate(pages):
                    add_content_slide(prs, s["title"], chunk, deck_label, page,
                                      total, i + 1, len(pages),
                                      with_logo=with_logo)
                    page += 1
            elif kind == "table":
                tpages = chunk_table_rows(content)
                for i, chunk in enumerate(tpages):
                    add_table_slide(prs, s["title"], chunk, deck_label, page,
                                    total, i + 1, len(tpages),
                                    with_logo=with_logo)
                    page += 1
            elif kind == "math":
                add_equation_slide(prs, s["title"], content, deck_label, page,
                                   total, with_logo=with_logo)
                page += 1

        figs = s["figures"]
        for idx, fig in enumerate(figs):
            caption = s["captions"][idx] if idx < len(s["captions"]) else None
            add_figure_slide(prs, s["title"], fig, deck_label, page, total,
                             caption=caption, fig_idx=idx + 1,
                             fig_total=len(figs), with_logo=with_logo)
            page += 1

    prs.save(out_path)
    print(f"  {nb_path.name} -> {out_path.name}  ({len(prs.slides)} slides)")


def ensure_dark_logo():
    """Auto-generate the black-text variant from the white-text logo if missing."""
    if not LOGO_PATH.exists() or LOGO_DARK_PATH.exists():
        return
    try:
        from PIL import Image
        import numpy as np
        arr = np.array(Image.open(LOGO_PATH).convert("RGBA"))
        r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
        mask = (a > 0) & (r > 220) & (g > 220) & (b > 220)
        arr[mask, 0:3] = 30
        Image.fromarray(arr, mode="RGBA").save(LOGO_DARK_PATH)
        print(f"  generated {LOGO_DARK_PATH.relative_to(PROJECT)} from white-text logo")
    except Exception as e:
        print(f"  could not auto-generate dark logo: {e}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild-originals", action="store_true",
                        help="Also rebuild the un-branded *.pptx files "
                             "(overwriting any existing ones in presentations/).")
    args = parser.parse_args()

    nb_files = sorted(NB_DIR.glob("*.ipynb"))
    print(f"Found {len(nb_files)} notebooks in {NB_DIR}")

    ensure_dark_logo()
    logo_available = LOGO_PATH.exists()
    if logo_available:
        print(f"Logo found at {LOGO_PATH.relative_to(PROJECT)} - "
              f"emitting {BRANDED_SUFFIX}.pptx variants.")
    else:
        print(f"No logo at {LOGO_PATH.relative_to(PROJECT)}. "
              f"Save the Swift Solar logo there, then re-run this script.")
        if not args.rebuild_originals:
            return

    for nb in nb_files:
        if args.rebuild_originals:
            build_deck(nb, OUT_DIR / (nb.stem + ".pptx"), with_logo=False)
        if logo_available:
            build_deck(nb, OUT_DIR / (nb.stem + BRANDED_SUFFIX + ".pptx"),
                       with_logo=True)

    print(f"\nDone. Output in {OUT_DIR}")


if __name__ == "__main__":
    main()
