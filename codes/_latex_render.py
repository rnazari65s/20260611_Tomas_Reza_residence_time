"""Compile a block-level LaTeX equation to a transparent PNG with a *real* LaTeX
engine (MiKTeX latex -> dvipng), so constructs that matplotlib mathtext cannot
parse (\\xrightarrow, \\text, \\begin{aligned}, multi-line $$...$$, ...) render
correctly on the slides.

Pipeline:  expr -> standalone .tex -> latex -> .dvi -> dvipng -> transparent .png

Falls back to None if no LaTeX toolchain is present (caller then uses its own
mathtext / unicode fallback).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import hashlib

# Resolve the MiKTeX binaries even if they are not on PATH for this process.
_MIKTEX = r"C:\Program Files\MiKTeX\miktex\bin\x64"


def _exe(name):
    p = shutil.which(name)
    if p:
        return p
    cand = os.path.join(_MIKTEX, name + ".exe")
    return cand if os.path.exists(cand) else None


LATEX = _exe("latex")
DVIPNG = _exe("dvipng")

_CACHE: dict[str, bytes | None] = {}

# A self-contained preamble. mathtools pulls in amsmath; chemarrow-free.
_PREAMBLE = r"""\documentclass[12pt,border=4pt]{standalone}
\usepackage{amsmath,amssymb,mathtools}
\usepackage[dvipsnames]{xcolor}
\renewcommand{\familydefault}{\sfdefault}
\begin{document}
{\color[HTML]{2A2A2A}"""
_POSTAMBLE = "}\n\\end{document}\n"


def _wrap_math(expr: str) -> str:
    """Wrap the raw equation body in display math ($\\displaystyle ...$).

    standalone's default \\[ \\] does not enter math mode reliably, so we use an
    explicit inline display. Multi-line bodies (containing \\\\) are stacked with
    a gathered environment.
    """
    body = expr.strip()
    # Drop any surrounding $$ / $ the notebook author left in.
    body = re.sub(r"^\$+", "", body)
    body = re.sub(r"\$+$", "", body).strip()
    has_env = bool(re.search(r"\\begin\{", body))
    has_break = "\\\\" in body
    if has_env:
        return "$\\displaystyle " + body + "$"
    if has_break:
        # multi-line, no explicit environment -> stack the lines, centered
        return "$\\displaystyle \\begin{gathered}" + body + "\\end{gathered}$"
    return "$\\displaystyle " + body + "$"


def available() -> bool:
    return bool(LATEX and DVIPNG)


def render_latex_png(expr: str, dpi: int = 220) -> bytes | None:
    """Return transparent-PNG bytes for the equation, or None on failure."""
    if not available():
        return None
    key = hashlib.md5((expr + f"|{dpi}").encode("utf-8")).hexdigest()
    if key in _CACHE:
        return _CACHE[key]

    tex = _PREAMBLE + _wrap_math(expr) + _POSTAMBLE
    out = None
    with tempfile.TemporaryDirectory() as d:
        texf = os.path.join(d, "eq.tex")
        with open(texf, "w", encoding="utf-8") as fh:
            fh.write(tex)
        try:
            r = subprocess.run(
                [LATEX, "-interaction=nonstopmode", "-halt-on-error",
                 "-output-directory", d, texf],
                cwd=d, capture_output=True, text=True, timeout=60)
            dvi = os.path.join(d, "eq.dvi")
            if r.returncode == 0 and os.path.exists(dvi):
                png = os.path.join(d, "eq.png")
                rp = subprocess.run(
                    [DVIPNG, "-D", str(dpi), "-T", "tight", "-bg", "Transparent",
                     "-q", "-o", png, dvi],
                    cwd=d, capture_output=True, text=True, timeout=60)
                if rp.returncode == 0 and os.path.exists(png):
                    with open(png, "rb") as fh:
                        out = fh.read()
        except Exception:
            out = None
    _CACHE[key] = out
    return out


if __name__ == "__main__":
    # Smoke test with the two equations that broke under mathtext.
    tests = {
        "impurity_reaction":
            r"\mathrm{HC(=NH)NH_2^+\,I^-}\;\xrightarrow{\Delta}\;\text{formamidine}"
            r"\;\rightarrow\;\mathrm{HCN}\;+\;\mathrm{NH_3}\;(+\ \text{sym-triazine},"
            r"\ \mathrm{HI})",
        "knudsen":
            r"\lambda(P,T) = \frac{k_B T}{\sqrt{2}\,\pi\,d_\mathrm{N2}^2\,P},"
            r"\quad\quad \mathrm{Kn} = \frac{\lambda}{d}.",
    }
    print("LATEX =", LATEX)
    print("DVIPNG =", DVIPNG)
    print("available:", available())
    for name, expr in tests.items():
        data = render_latex_png(expr)
        ok = data is not None
        print(f"  {name:20s} -> {'OK ' + str(len(data)) + ' bytes' if ok else 'FAILED'}")
        if ok:
            with open(f"_eqtest_{name}.png", "wb") as fh:
                fh.write(data)
