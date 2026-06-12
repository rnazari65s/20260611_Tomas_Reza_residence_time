"""Scan the _swiftsolar decks for leftover LaTeX artifacts in text runs."""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import glob, re, collections
from pptx import Presentation

def runs_of(shape):
    if shape.shape_type == 6:
        for s in shape.shapes:
            yield from runs_of(s)
    if shape.has_text_frame:
        for p in shape.text_frame.paragraphs:
            for r in p.runs:
                yield r.text
    if shape.has_table:
        for row in shape.table.rows:
            for c in row.cells:
                for p in c.text_frame.paragraphs:
                    for r in p.runs:
                        yield r.text

# token patterns that indicate un-rendered LaTeX
TOK = re.compile(
    r"\\[a-zA-Z]+"            # \tau \times \mathrm ...
    r"|\\[%&$#_{}]"           # escaped specials \% \& ...
    r"|[_^]\{[^}]*\}"         # _{95\%}  ^{2}
    r"|[A-Za-z0-9]_[A-Za-z0-9\\%]"  # t_9  k_B  t_\
    r"|\$[^$]{0,40}\$"        # $...$ inline math
)

cnt = collections.Counter()
sample = {}
files = sorted(glob.glob("presentations/*_swiftsolar.pptx"))
for f in files:
    prs = Presentation(f)
    for s in prs.slides:
        for sh in s.shapes:
            for t in runs_of(sh):
                for m in TOK.finditer(t):
                    g = m.group(0)
                    cnt[g] += 1
                    sample.setdefault(g, t.strip()[:75])

print(f"Scanned {len(files)} decks.  Distinct artifact tokens: {len(cnt)}\n")
for tok, n in cnt.most_common(60):
    print(f"  {n:4d}  {tok!r:20}  e.g. {sample[tok]!r}")
