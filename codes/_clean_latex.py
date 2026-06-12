"""Clean leftover LaTeX artifacts out of the PPTX text runs.

Conservative: a run is only touched if it actually contains LaTeX
(a backslash command, or a `_{...}` / `^{...}` script). That protects
filenames (FAI_..._kinetics.ipynb), code (vapor_pressure_Pa(T_K,...)),
URLs and plain physics like J_m / E_a, which merely share the `_` char.

Usage:
  python codes/_clean_latex.py --dry  presentations/<deck>.pptx     # show before->after
  python codes/_clean_latex.py --apply presentations/<deck>.pptx     # rewrite in place
"""
import sys, re, glob
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
from pptx import Presentation

SUP = {**{c: s for c, s in zip("0123456789+-=()ni",
                               "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")}}
SUB = {**{c: s for c, s in zip("0123456789+-=()aeoxhklmnpst",
                               "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜ")}}

SYMBOLS = {
    r"\\times": "×", r"\\cdot": "·", r"\\approx": "≈", r"\\sim": "~",
    r"\\propto": "∝", r"\\leq": "≤", r"\\le": "≤", r"\\geq": "≥", r"\\ge": "≥",
    r"\\neq": "≠", r"\\pm": "±", r"\\mp": "∓", r"\\ll": "≪", r"\\gg": "≫",
    r"\\Longrightarrow": "⟹", r"\\Rightarrow": "⇒", r"\\Leftrightarrow": "⇔",
    r"\\rightarrow": "→", r"\\leftarrow": "←", r"\\to": "→",
    r"\\infty": "∞", r"\\partial": "∂", r"\\nabla": "∇",
    r"\\cdots": "⋯", r"\\ldots": "…", r"\\dots": "…",
    r"\\Delta": "Δ", r"\\Sigma": "Σ", r"\\Omega": "Ω", r"\\Pi": "Π",
    r"\\alpha": "α", r"\\beta": "β", r"\\gamma": "γ", r"\\delta": "δ",
    r"\\epsilon": "ε", r"\\varepsilon": "ε", r"\\zeta": "ζ", r"\\eta": "η",
    r"\\theta": "θ", r"\\kappa": "κ", r"\\lambda": "λ", r"\\mu": "µ",
    r"\\nu": "ν", r"\\xi": "ξ", r"\\rho": "ρ", r"\\sigma": "σ",
    r"\\tau": "τ", r"\\phi": "φ", r"\\varphi": "φ", r"\\chi": "χ",
    r"\\psi": "ψ", r"\\omega": "ω", r"\\pi": "π",
    r"\\exp": "exp", r"\\ln": "ln", r"\\log": "log",
    r"\\sin": "sin", r"\\cos": "cos", r"\\tan": "tan",
    r"\\max": "max", r"\\min": "min", r"\\deg": "°",
}


def _script(x, table):
    if re.fullmatch(r"[0-9+\-=()%]+", x):           # pure number/sign (% kept)
        return "".join(table.get(c, c) for c in x)
    return None


def _balanced(s, j):
    """s[j] == '{'. Return (inner_text, index_just_after_matching_'}')."""
    depth = 0
    for k in range(j, len(s)):
        if s[k] == "{":
            depth += 1
        elif s[k] == "}":
            depth -= 1
            if depth == 0:
                return s[j + 1:k], k + 1
    return s[j + 1:], len(s)            # unbalanced: take the rest


def drop_annotated(s, cmds=("underbrace", "overbrace", "cancel")):
    """Remove \\underbrace{content}_{label} -> content (any nesting depth),
    dropping the _{label}/^{label} annotation."""
    for cmd in cmds:
        marker = "\\" + cmd + "{"
        while True:
            i = s.find(marker)
            if i < 0:
                break
            content, k = _balanced(s, i + len("\\" + cmd))
            if k < len(s) and s[k] in "_^" and k + 1 < len(s) and s[k + 1] == "{":
                _, k = _balanced(s, k + 1)      # skip the label group
            s = s[:i] + content + s[k:]
    return s


def _sub_repl(m):
    x = m.group(1)
    s = _script(x, SUB)
    return s if s is not None else "_" + x          # word subscript -> _word


def _sup_repl(m):
    x = m.group(1)
    s = _script(x, SUP)
    return s if s is not None else "^(" + x + ")"


def clean_text(t):
    if ("\\" not in t) and ("_{" not in t) and ("^{" not in t):
        return t                                    # no LaTeX -> leave untouched
    s = t
    # 0) garbled percent left by the notebook->pptx converter: t₉₅_\_% -> t₉₅%
    s = re.sub(r"_\\+_?%", "%", s)
    # 1) escaped specials and line breaks
    s = s.replace(r"\%", "%").replace(r"\_", "_").replace(r"\&", "&")
    s = s.replace(r"\#", "#").replace(r"\$", "$")
    s = re.sub(r"\\\\", " ", s)
    # 2) spacing commands
    s = re.sub(r"\\[,;:!]", " ", s)
    s = re.sub(r"\\q?quad", "  ", s)
    # 3) symbols / greek / functions
    for pat, rep in SYMBOLS.items():
        s = re.sub(pat + r"(?![a-zA-Z])", rep, s)
    # 4) under/overbrace with annotation label -> keep content, drop label
    #    (balanced-brace scan handles \frac etc. nested inside)
    s = drop_annotated(s)
    # 5) other brace constructs, innermost-first, until stable
    for _ in range(14):
        before = s
        s = re.sub(r"\\(?:boxed|mathrm|mathbf|mathit|mathcal|mathsf|mathbb|"
                   r"text|operatorname|hat|vec|bar|tilde)"
                   r"\{([^{}]*)\}", r"\1", s)
        s = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", s)
        s = re.sub(r"√\{([^{}]*)\}", r"√(\1)", s)
        s = re.sub(r"\\x?(?:rightarrow|leftarrow)\{([^{}]*)\}", " → ", s)
        s = re.sub(r"\^\{([^{}]*)\}", _sup_repl, s)
        s = re.sub(r"_\{([^{}]*)\}", _sub_repl, s)
        if s == before:
            break
    # 5) bare single-char scripts (math runs only): NH_3 -> NH₃ , T_w^4 -> T_w⁴
    s = re.sub(r"\^(-?[0-9]+)", lambda m: "".join(SUP.get(c, c) for c in m.group(1)), s)
    s = re.sub(r"_([0-9]+)", lambda m: "".join(SUB[c] for c in m.group(1)), s)
    s = re.sub(r"\^([A-Za-z][A-Za-z0-9]*)", r"^(\1)", s)   # bare ^particle -> ^(particle)
    # 6) sizing/delimiter commands
    s = re.sub(r"\\(?:left|right|bigg|Bigg|big|Big|bigl|bigr|Bigl|Bigr)\b", "", s)
    # 7) drop any remaining bare commands, orphan backslashes (e.g. \{120..140\}
    #    left as \120..140\), then stray grouping braces
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = s.replace("\\", "")
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    return s


def iter_runs(shape):
    if shape.shape_type == 6:
        for s in shape.shapes:
            yield from iter_runs(s)
    if shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            for r in p.runs:
                yield r
    if shape.has_table:
        for row in shape.table.rows:
            for c in row.cells:
                for p in c.text_frame.paragraphs:
                    for r in p.runs:
                        yield r


def process(path, apply):
    prs = Presentation(path)
    changed = 0
    for si, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            for run in iter_runs(sh):
                new = clean_text(run.text)
                if new != run.text:
                    changed += 1
                    if apply:
                        run.text = new
                    else:
                        print(f"  s{si:>2}  {run.text!r}\n      ->{new!r}")
    if apply:
        prs.save(path)
        print(f"APPLIED {changed} run edits -> {path}")
    else:
        print(f"[dry] {changed} runs would change in {path}")
    return changed


if __name__ == "__main__":
    mode = sys.argv[1]
    apply = mode == "--apply"
    for pat in sys.argv[2:]:
        for f in glob.glob(pat):
            process(f, apply)
