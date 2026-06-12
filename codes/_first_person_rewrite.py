"""Rewrite notebook markdown into a first-person *presenter* voice — as if Reza is
presenting the notebook to the group — without disturbing code, math, data, tables,
links, block-quotes (e.g. patent quotations) or the reference lists.

Three moves per notebook:
  1. Insert a spoken **Presenter's note** intro cell right after the title block.
  2. After every level-2 `## ` section heading, add a first-person spoken lead-in.
  3. Apply grammatically-safe pronoun/phrase shifts (we->I, our->my, "Let us"->
     "Let me", "Note that"->"Notice that", "it can be seen"->"you can see", ...).

Usage:
  python codes/_first_person_rewrite.py --dry  notebooks/<nb>.ipynb     # preview
  python codes/_first_person_rewrite.py --apply notebooks/*.ipynb        # rewrite
"""
from __future__ import annotations
import sys, re, json, glob

MARKER = "Presenter's note"

# --- protect spans that must never be touched -------------------------------
def protect(text):
    store = []
    def stash(m):
        store.append(m.group(0))
        return f"\x00{len(store)-1}\x00"
    text = re.sub(r"`[^`]*`", stash, text)               # inline code
    text = re.sub(r"\$\$.*?\$\$", stash, text, flags=re.S)  # block math
    text = re.sub(r"\$[^$\n]+\$", stash, text)            # inline math
    text = re.sub(r"\[[^\]]*\]\([^)]*\)", stash, text)    # [text](url) links
    return text, store

def restore(text, store):
    # loop until stable: a protected span (e.g. a link) may itself contain another
    # placeholder (e.g. inline code in the link text), which a single pass misses.
    for _ in range(10):
        new = re.sub(r"\x00(\d+)\x00", lambda m: store[int(m.group(1))], text)
        if new == text:
            break
        text = new
    return text

# --- pronoun + phrase rules (order matters: multiword before bare) ----------
RULES = [
    (r"\bWe're\b", "I'm"), (r"\bwe're\b", "I'm"),
    (r"\bWe've\b", "I've"), (r"\bwe've\b", "I've"),
    (r"\bWe'll\b", "I'll"), (r"\bwe'll\b", "I'll"),
    (r"\bWe'd\b", "I'd"), (r"\bwe'd\b", "I'd"),
    (r"\bWe are\b", "I am"), (r"\bwe are\b", "I am"),
    (r"\bWe were\b", "I was"), (r"\bwe were\b", "I was"),
    (r"\bLet us\b", "Let me"), (r"\blet us\b", "let me"),
    (r"\bWe\b", "I"), (r"\bwe\b", "I"),
    (r"\bOur\b", "My"), (r"\bour\b", "my"),
    (r"\bOurs\b", "Mine"), (r"\bours\b", "mine"),
    (r"\bourselves\b", "myself"),
    (r"\bus\b", "me"),
    (r"\bNote that\b", "Notice that"), (r"\bnote that\b", "notice that"),
    (r"\bRecall that\b", "Remember that"), (r"\brecall that\b", "remember that"),
    (r"\bIt can be seen that\b", "You can see that"),
    (r"\bit can be seen that\b", "you can see that"),
    (r"\bOne can see\b", "You can see"), (r"\bone can see\b", "you can see"),
    (r"\bas we will see\b", "as I'll show you"),
]

# "us" is risky (US patents, US units). Only convert standalone lowercase "us"
# that is clearly the pronoun — guard by requiring a lowercase letter/space around
# and not preceded by a digit or capital (handled by \bus\b on lowercased word; the
# protect() step already shielded code/links, and patents read "US 2,042,451").

LEADINS = [
    "Let me walk you through {t}.",
    "Now let me turn to {t}.",
    "Next, I want to take you through {t}.",
    "Here, let me show you {t}.",
    "Let me move on to {t}.",
    "Let me take a moment on {t}.",
]

def is_ref_heading(line):
    # allow a leading section number, e.g. "## 7. References"
    return bool(re.match(r"^#{1,3}\s*(?:\d+(?:\.\d+)*\.?\s*)?References?\b",
                         line.strip()))

def heading_topic(htext):
    """Strip a leading 'N. ' / 'N.N ' and trailing punctuation for a lead-in."""
    t = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s*", "", htext).strip()
    t = re.sub(r"\s*[:.]$", "", t)
    # lower-case the first letter unless it looks like an acronym/proper token
    if t[:1].isupper() and not (len(t) > 1 and t[1].isupper()):
        t = t[0].lower() + t[1:]
    return t

def transform_prose(text):
    """Apply pronoun/phrase rules to ordinary prose, protecting tables/quotes."""
    out = []
    for line in text.splitlines(keepends=True):
        bare = line.strip()
        if bare.startswith(">") or bare.startswith("|") or bare.startswith("#"):
            out.append(line)                      # quotes, tables, headings: leave
            continue
        body, store = protect(line)
        for pat, rep in RULES:
            body = re.sub(pat, rep, body)
        out.append(restore(body, store))
    return "".join(out)

def add_leadins(text, counter):
    """Insert a first-person lead-in after each level-2 `## ` heading."""
    lines = text.splitlines(keepends=True)
    out = []
    for line in lines:
        out.append(line)
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m and not line.startswith("###") and not is_ref_heading(line):
            topic = heading_topic(m.group(1))
            lead = LEADINS[counter[0] % len(LEADINS)].format(t=topic)
            counter[0] += 1
            nl = "\n" if not line.endswith("\n") else ""
            out.append(f"{nl}\n*{lead}*\n")
    return "".join(out)

def intro_cell(deck_title):
    body = (
        f"### {MARKER}\n\n"
        f"Hi everyone — I'm **Reza Nazari** from **Swift Solar**. In the next few "
        f"minutes I'll walk you through **{deck_title}**: what I set out to answer, "
        f"what I did, what I found, and what I think it means for our process. "
        f"I'll keep the reasoning in plain language as I go — please jump in with "
        f"questions whenever you like.\n"
    )
    return {"cell_type": "markdown", "metadata": {},
            "id": "presenter-intro", "source": [body]}

def deck_title_of(cells):
    for c in cells:
        if c["cell_type"] != "markdown":
            continue
        src = "".join(c["source"]) if isinstance(c["source"], list) else c["source"]
        for line in src.splitlines():
            m = re.match(r"^#\s+(.+)", line)
            if m:
                h = m.group(1).strip()
                if "Nazari" in h or ("Swift Solar" in h and ";" in h):
                    continue            # banner — skip
                return h
    return "this analysis"

def process(path, apply):
    nb = json.load(open(path, encoding="utf-8"))
    cells = nb["cells"]
    already = any(
        c["cell_type"] == "markdown" and MARKER in (
            "".join(c["source"]) if isinstance(c["source"], list) else c["source"])
        for c in cells)
    title = deck_title_of(cells)

    counter = [0]
    changed = 0
    for c in cells:
        if c["cell_type"] != "markdown":
            continue
        src = "".join(c["source"]) if isinstance(c["source"], list) else c["source"]
        if MARKER in src:
            continue
        new = src
        if not is_ref_heading_cell(src):
            new = transform_prose(new)
            new = add_leadins(new, counter)
        else:
            new = transform_prose_refs(new)   # only safe pronouns, no lead-ins
        if new != src:
            changed += 1
            c["source"] = new.splitlines(keepends=True)

    # open the talk with the presenter intro (very top of the notebook)
    if not already:
        cells.insert(0, intro_cell(title))

    if apply:
        json.dump(nb, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"APPLIED  ({changed} cells touched, +1 intro)  {path}")
    else:
        print(f"[dry] {changed} cells would change (+1 intro)  ->  title: {title!r}")
    return changed

def is_ref_heading_cell(src):
    return bool(re.search(r"^#{1,3}\s*References?\b", src, re.M))

def transform_prose_refs(text):
    """In a reference cell, leave citations alone entirely (no first-person)."""
    return text

if __name__ == "__main__":
    mode = sys.argv[1]
    apply = mode == "--apply"
    files = []
    for pat in sys.argv[2:]:
        files += glob.glob(pat)
    for f in sorted(set(files)):
        process(f, apply)
