"""Repair the two corrected take-away cells (a shell-quoting slip put a literal
BEL \\x07 into one and may have mangled math in the other). Pure-Python, raw
strings, no shell escaping involved."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NB = os.path.join(os.path.dirname(HERE), "notebooks")

VAC_TEXT = r"""**Take-away.** The ranking turns the recommendation list into a shopping list,
and it corrects my own intuition. **For $t_{95}$** the geometry rules: particle
diameter (|ρ|≈0.80) and the radiative coupling ε (≈0.40) tower over the wall
temperature (≈0.31) and even ΔH (≈0.19) — so PSD control and a high-emissivity
(blackened) hot zone buy more evaporation speed than chasing thermochemistry.
**For the surviving catalytic decomposition** the order flips: the sublimation
thermochemistry ΔH (≈0.75) and ΔS (≈0.50) dominate — they set how long the
particle stays warm — ahead of the catalytic barrier itself (≈0.30) and α (≈0.29).
**Measurement priority therefore: (1) the PSD, (2) ΔH_sub/ΔS_sub by Knudsen
effusion, (3) ε of the actual powder; α can wait** — exactly the opposite of what
the 1/α isothermal scaling would have suggested.
"""

CG_TEXT = r"""**Take-away.** Two robust facts. (1) **The isothermal model overstates the
dry-channel decomposition by 3–4 orders of magnitude** at every pressure — the
isothermal estimate saturates at $f \approx 1$ over these long flights, while the
real (cooled) trajectory accumulates only $f \sim 10^{-4}$–$10^{-3}$. (2) **α
moves the answer far less than its isothermal 1/α scaling suggests**: dropping
α from 1 to 0.1 raises $f$ by ~13× (the particle evaporates slower *and* runs
warmer), which still leaves it ~300× below the isothermal number. The HCN risk in
this system is concentrated where the *catalysis* notebooks put it — on hot
catalytic surfaces — not in the flying powder.
"""

JOBS = [
    ("FAI_kinetics_extended_analysis.ipynb",
     "The ranking turns the recommendation list", VAC_TEXT),
    ("FAI_kinetics_extended_analysis_further_carrier_gas.ipynb",
     "Two robust facts.", CG_TEXT),
]

for fname, frag, text in JOBS:
    p = os.path.join(NB, fname)
    nb = json.load(open(p, encoding="utf-8"))
    hit = False
    for c in nb["cells"]:
        if c["cell_type"] == "markdown" and frag in "".join(c["source"]):
            c["source"] = text.splitlines(keepends=True)
            hit = True
    raw = json.dumps(nb)
    bad = sum(raw.count(ch) for ch in ("\\u0007", "\\u0008", "\\u000b"))
    json.dump(nb, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{fname}: replaced={hit}, control-chars-after={bad}")
