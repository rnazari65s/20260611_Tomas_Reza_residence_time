"""One-shot builder for FAI_impurity_catalysis_analysis.ipynb.

Assembles the notebook with nbformat so the JSON is always valid; the caller
executes it with nbconvert. Disposable (kept in codes/ for reproducibility).
"""
import nbformat as nbf
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell

RESULTS_SUBDIR = "202606041709_impurity_catalysis_analysis"

nb = new_notebook()
cells = []
md = lambda s: cells.append(new_markdown_cell(s))
code = lambda s: cells.append(new_code_cell(s))

# ----------------------------------------------------------------- title
md(r"""# Reza Nazari ; Swift Solar ; 6/4/2026

# Which trace-metal impurities in the graphite grades catalyse FAI decomposition?

**Complementary** to
[FAI_decomposition_catalysis_by_construction_materials.ipynb](FAI_decomposition_catalysis_by_construction_materials.ipynb)
(which compared whole materials — 316 SS vs graphite vs SiC). Here we go one level
deeper and ask: given the **typical-impurity (ppm) specs of two candidate graphite
grade groups**, *which individual impurities are catalytically dangerous for FAI
decomposition, and which grade group is the cleaner choice?*

| Grade group | Grades |
|---|---|
| **A** | 2020, 2910, 2191, 2303 |
| **B** | 2124, 2230, 2234, 2320, 2160, 2114, E+25, E+30 |

## How the question is answered

FAI (formamidinium iodide) decomposes on heating to **HCN + sym-triazine + NH₃ +
HI**; the formamidinium cation is the **imino analogue of formamide**, and the
*formamide → HCN + H₂O* dehydration is a century-old industrially **metal-oxide-
catalysed** reaction. So the trace metals in the graphite are exactly the species
that can lower the FAI decomposition barrier at a hot surface. We:

1. classify each of the 18 listed impurities by its **catalytic mechanism**;
2. assign a literature-anchored **Catalytic Potency Index (CPI, 0–3)**;
3. multiply CPI × concentration to get each impurity's **catalytic load**, and sum
   to compare grade group A vs B.

## Headline result

**Group B is the cleaner construction material — about 1.7× lower total catalytic
load.** Both groups are dominated by **iron**; the A-vs-B gap is driven by
**iron, calcium, vanadium (8× higher in A) and nickel**. The single biggest
red-flag differentiator is **vanadium** (40 ppm in A vs 5 ppm in B) — a classic
ammoxidation→HCN catalyst — followed by the higher Fe/Ni/Co of group A.""")

# ----------------------------------------------------------------- data
code(r"""import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RESULTS_DIR = os.path.join("..", "results", "%s")
os.makedirs(RESULTS_DIR, exist_ok=True)
def save(fig, name):
    fig.savefig(name, dpi=150, bbox_inches="tight")
    fig.savefig(os.path.join(RESULTS_DIR, name), dpi=150, bbox_inches="tight")

# Typical impurities (ppm) exactly as supplied for the two grade groups
ELEMENTS = ["Lithium","Boron","Sodium","Magnesium","Aluminum","Silicon","Potassium",
            "Calcium","Titanium","Vanadium","Chromium","Manganese","Iron","Cobalt",
            "Nickel","Copper","Zinc","Lead"]
SYM = ["Li","B","Na","Mg","Al","Si","K","Ca","Ti","V","Cr","Mn","Fe","Co","Ni","Cu","Zn","Pb"]
GROUP_A = [35, 4, 18, 15, 15, 90, 40, 250, 20, 40, 3, 2, 200, 9, 30, 5, 5, 5]
GROUP_B = [30, 3,  5,  3, 10,100, 25, 125, 25,  5, 3, 2, 135, 5, 10, 4, 6, 4]

df = pd.DataFrame({"Element": ELEMENTS, "Sym": SYM,
                   "A (2020/2910/2191/2303) ppm": GROUP_A,
                   "B (2124/2230/.../E+30) ppm": GROUP_B})
df["A - B (ppm)"] = df["A (2020/2910/2191/2303) ppm"] - df["B (2124/2230/.../E+30) ppm"]
print("Total listed impurities:  A =", sum(GROUP_A), "ppm   B =", sum(GROUP_B), "ppm")
df""" % RESULTS_SUBDIR)

# ----------------------------------------------------------------- background
md(r"""## 1. Background — how a hot surface catalyses FAI decomposition

The neat-FAI decomposition pathway (TGA-MS, [Ferdani 2019](https://pubs.rsc.org/en/content/articlelanding/2019/ta/c9ta06058h),
[Latini 2021](https://pubs.acs.org/doi/10.1021/acs.jpcc.1c06729)):

$$
\mathrm{HC(=NH)NH_2^+\,I^-}\;\xrightarrow{\Delta}\;\text{formamidine}\;\rightarrow\;
\mathrm{HCN}\;+\;\mathrm{NH_3}\;(+\ \text{sym-triazine},\ \mathrm{HI})
$$

with an inert-crucible onset of ~250–280 °C and a dry-channel barrier
$E_a\approx250$ kJ/mol. A surface lowers that barrier wherever it offers a
**Lewis-acid (or redox) site** that stabilises the rate-limiting C–N/C–H bond
cleavage. The relevant primary evidence, all in this repo's `references/`:

- **Formamide → HCN dehydration is the textbook metal-oxide-catalysed reaction.**
  [US 2,042,451 (DuPont, 1936)](https://patents.google.com/patent/US2042451/en):
  *"the oxides of **zinc, manganese, aluminum, chromium and tin** are effective
  for the catalytic dehydration of formamide to produce hydrocyanic acid"*
  (ZnO 89 %, MnO 83 %, Al₂O₃ 79–85 %, Cr-oxide 75–80 % conversion) — and notably
  *"copper oxide apparently tends to catalyse undesired side reactions."*
- [US 4,693,877 (BASF, 1987)](https://patents.google.com/patent/US4693877A/en):
  formamide → HCN over **Cr–Ni stainless steel** (18–21 % Cr, 9–13 % Ni, bal. Fe)
  and over **iron-oxide / zinc-oxide on silica**; *alkali-metal content lowers the
  HCN yield* (alkali poisons the dehydration catalyst).
- **Direct FAI evidence:** [Min 2020](https://pubs.rsc.org/en/content/articlehtml/2020/ma/d0ma00624f)
  — **NiO drops the FAI decomposition onset by ~80 °C** (280 → 200 °C, forming
  NiI₂); but **TiO₂ is essentially benign** (stability FAI ≈ FAI+TiO₂ > FAI+NiO).
- **Ammoxidation analogy:** V₂O₅ and Fe–Mo oxides are the classic catalysts that
  convert hydrocarbons/alcohols + NH₃ → nitriles incl. **HCN** — making
  **vanadium and iron** the strongest "HCN-former" red flags.

So nearly every **redox-active transition metal** (Fe, Ni, V, Cr, Mn, Co, Cu) is
catalytic for the HCN channel; **Zn/Al/Mg** oxides are moderate dehydration
catalysts; **alkali / alkaline-earth** elements are weak (and alkali may even
*suppress* the surface HCN channel); **Ti is benign for FAI specifically**; **Si**
is the inert support.""")

# ----------------------------------------------------------------- CPI table
md(r"""## 2. Catalytic Potency Index (CPI)

A **semi-quantitative, literature-anchored** index (0 = inert, 3 = strong HCN-
forming catalyst). It is a *mechanistic ranking*, **not** a set of measured rate
constants — see the caveats in §5. Each weight is justified by the evidence
column below.""")

code(r"""# CPI weight (0-3), mechanism class, and the supporting evidence for each element
CPI = {
 "V":  (3.0, "redox / ammoxidation", "V2O5 ammoxidation -> nitriles/HCN; formamide decomposition over V-oxide"),
 "Fe": (3.0, "redox / dehydration",  "Fe-oxide/ZnO-on-silica & Cr-Ni-steel formamide->HCN (BASF); Fe-Mo ammoxidation"),
 "Ni": (3.0, "redox / C-N scission", "NiO drops FAI onset ~80C ->NiI2 (Min 2020); Cr-Ni steel HCN catalyst"),
 "Cr": (2.8, "redox / Lewis acid",   "Cr-oxide 75-80% formamide->HCN (DuPont); Cr-Ni steel (BASF)"),
 "Mn": (2.5, "redox oxidation",      "Mn-oxide 83% formamide->HCN (DuPont); multivalent"),
 "Cu": (2.3, "redox + iodide cycle", "CuO catalyses (undesired) side reactions (DuPont); Cu+/Cu2+, I-/I2"),
 "Zn": (2.0, "Lewis acid (ZnO)",     "ZnO 89% formamide->HCN, highest in DuPont set; Fe-ox/ZnO-on-silica"),
 "Co": (2.0, "redox dehydrogenation","Co/Ni analogue; redox C-N/C-H activation"),
 "Al": (1.5, "Lewis acid (Al2O3)",   "Al2O3 79-85% formamide->HCN with air >500C (DuPont/BASF); inert at low T"),
 "Pb": (1.3, "soft Lewis acid",      "perovskite B-cation; soft acid, halide affinity"),
 "Ca": (1.0, "Lewis base (CaO)",     "basic oxide -> deprotonation of FA+; high concentration"),
 "Mg": (1.0, "Lewis base (MgO)",     "basic oxide; Mg-silicate (forsterite) catalyses HCN polymerisation"),
 "Ti": (0.6, "Lewis acid (benign)",  "TiO2 acidic in general BUT empirically benign for FAI (Min 2020)"),
 "B":  (0.5, "mild Lewis acid",      "B2O3 weak acid / glass former"),
 "Si": (0.3, "inert support",        "SiO2 is the catalyst CARRIER, not the active phase"),
 "Na": (0.3, "alkali (suppressant)", "alkali content lowers formamide->HCN yield (BASF); iodide flux"),
 "K":  (0.3, "alkali (suppressant)", "alkali poisons dehydration catalyst (BASF); iodide flux"),
 "Li": (0.3, "alkali (suppressant)", "alkali; weak base / iodide flux"),
}

cpi_w   = np.array([CPI[s][0] for s in SYM])
cpi_cls = [CPI[s][1] for s in SYM]
cpi_ev  = [CPI[s][2] for s in SYM]
cpi_df = pd.DataFrame({"Sym": SYM, "Element": ELEMENTS, "CPI weight": cpi_w,
                       "Mechanism class": cpi_cls, "Evidence (see References)": cpi_ev}
                      ).sort_values("CPI weight", ascending=False).reset_index(drop=True)
cpi_df""")

# ----------------------------------------------------------------- scoring
md(r"""## 3. Catalytic load = CPI × concentration

The catalytic burden each impurity contributes is its **CPI weight × its ppm
concentration**. Summing over all impurities gives a single comparative score per
grade group. We also report a **redox-transition-metal-only subscore**
(V, Cr, Mn, Fe, Co, Ni, Cu, Zn — the impurities with *direct* formamide→HCN /
ammoxidation evidence), because those weights are the most certain.""")

code(r"""A = np.array(GROUP_A, float); B = np.array(GROUP_B, float)
loadA = cpi_w * A
loadB = cpi_w * B
totA, totB = loadA.sum(), loadB.sum()

redox = np.array([s in {"V","Cr","Mn","Fe","Co","Ni","Cu","Zn"} for s in SYM])
subA, subB = loadA[redox].sum(), loadB[redox].sum()

print(f"TOTAL catalytic load      A = {totA:7.1f}   B = {totB:7.1f}   ->  A/B = {totA/totB:.2f}x")
print(f"Redox-metal subscore      A = {subA:7.1f}   B = {subB:7.1f}   ->  A/B = {subA/subB:.2f}x")
print()
order = np.argsort(loadA)[::-1]
print(f"{'elem':>5} {'A ppm':>6} {'B ppm':>6} {'CPI':>4} {'loadA':>7} {'loadB':>7} {'dA-B':>7}")
for i in order:
    print(f"{SYM[i]:>5} {A[i]:6.0f} {B[i]:6.0f} {cpi_w[i]:4.1f} {loadA[i]:7.1f} {loadB[i]:7.1f} {loadA[i]-loadB[i]:7.1f}")""")

# ----------------------------------------------------------------- fig 1
code(r"""# Fig 1 - raw impurity concentrations, A vs B (log scale)
x = np.arange(len(SYM)); w = 0.4
fig, ax = plt.subplots(figsize=(13, 5))
ax.bar(x - w/2, A, w, label="Group A (2020/2910/2191/2303)", color="tab:red", alpha=0.85)
ax.bar(x + w/2, B, w, label="Group B (2124/2230/.../E+30)", color="tab:blue", alpha=0.85)
ax.set_yscale("log")
ax.set_xticks(x); ax.set_xticklabels(SYM)
ax.set_ylabel("Concentration (ppm, log scale)")
ax.set_title("Typical trace-metal impurities of the two graphite grade groups")
ax.legend(); ax.grid(axis="y", alpha=0.3, which="both")
save(fig, "fai_imp_concentrations.png")
plt.show()""")

# ----------------------------------------------------------------- fig 2
code(r"""# Fig 2 - catalytic LOAD (CPI x ppm), A vs B, sorted by group-A load
order = np.argsort(loadA)[::-1]
xs = np.arange(len(SYM))
fig, ax = plt.subplots(figsize=(13, 5))
ax.bar(xs - w/2, loadA[order], w, label="Group A", color="tab:red", alpha=0.85)
ax.bar(xs + w/2, loadB[order], w, label="Group B", color="tab:blue", alpha=0.85)
ax.set_xticks(xs); ax.set_xticklabels([SYM[i] for i in order])
ax.set_ylabel("Catalytic load  =  CPI weight x ppm")
ax.set_title("Catalytic load per impurity (sorted) — Fe, Ca, V, Ni dominate")
for i, idx in enumerate(order[:5]):
    ax.annotate(f"{loadA[idx]:.0f}", (i - w/2, loadA[idx]), ha="center", va="bottom", fontsize=8, color="tab:red")
ax.legend(); ax.grid(axis="y", alpha=0.3)
save(fig, "fai_imp_catalytic_load.png")
plt.show()""")

# ----------------------------------------------------------------- fig 3
code(r"""# Fig 3 - what drives the A-vs-B gap (weighted differential, sorted)
diff = loadA - loadB
o = np.argsort(diff)
fig, ax = plt.subplots(figsize=(9, 6))
colors = ["tab:red" if d > 0 else "tab:blue" for d in diff[o]]
ax.barh([SYM[i] for i in o], diff[o], color=colors, alpha=0.85)
ax.axvline(0, color="k", lw=1)
ax.set_xlabel("Catalytic-load difference  (Group A − Group B)")
ax.set_title("What makes Group A more catalytic: Fe, Ca, V, Ni\n(red = worse in A, blue = worse in B)")
for i in o:
    if abs(diff[i]) > 5:
        ax.annotate(f"{diff[i]:+.0f}", (diff[i], SYM[i]),
                    ha="left" if diff[i] > 0 else "right",
                    va="center", fontsize=8)
ax.grid(axis="x", alpha=0.3)
save(fig, "fai_imp_difference.png")
plt.show()""")

# ----------------------------------------------------------------- fig 4
code(r"""# Fig 4 - summary scores: total load and redox-metal-only subscore
fig, ax = plt.subplots(figsize=(7.5, 5))
labels = ["Total catalytic\nload", "Redox-metal\nsubscore"]
xs = np.arange(2)
ax.bar(xs - w/2, [totA, subA], w, label="Group A", color="tab:red", alpha=0.85)
ax.bar(xs + w/2, [totB, subB], w, label="Group B", color="tab:blue", alpha=0.85)
for xi, (a, b) in zip(xs, [(totA, totB), (subA, subB)]):
    ax.annotate(f"{a:.0f}", (xi - w/2, a), ha="center", va="bottom", fontsize=9)
    ax.annotate(f"{b:.0f}", (xi + w/2, b), ha="center", va="bottom", fontsize=9)
    ax.annotate(f"A/B = {a/b:.2f}x", (xi, max(a, b)*0.5), ha="center", fontsize=10, fontweight="bold")
ax.set_xticks(xs); ax.set_xticklabels(labels)
ax.set_ylabel("Catalytic score (CPI × ppm, summed)")
ax.set_title("Group A carries ~1.7× the catalytic load of Group B")
ax.legend(); ax.grid(axis="y", alpha=0.3)
save(fig, "fai_imp_summary_scores.png")
plt.show()""")

# ----------------------------------------------------------------- findings
md(r"""## 4. Key findings

1. **Iron dominates both grades.** At 200 ppm (A) / 135 ppm (B) and CPI 3.0, Fe is
   the single largest catalytic contributor in *both* groups — it is the metal
   behind both the industrial formamide→HCN dehydration and the Fe–Mo
   ammoxidation route. No graphite grade here is "Fe-clean".
2. **Vanadium is the sharpest red flag and the biggest A/B differentiator in the
   transition-metal set.** Group A has **40 ppm V vs 5 ppm** in B — an 8× excess
   of a classic ammoxidation→HCN catalyst.
3. **Nickel and cobalt** are ~3× higher in A (Ni 30 vs 10, Co 9 vs 5). Ni is the
   one impurity with *direct* FAI evidence (NiO drops onset ~80 °C, Min 2020).
4. **Calcium** is the #2 raw contributor (250 vs 125 ppm) but via the *least
   certain* mechanism (base catalysis); the conclusion does not depend on it —
   the redox-metal-only subscore still gives **A/B ≈ 1.7×**.
5. **Group B is modestly higher only in benign elements** — Si (100 vs 90, inert
   support), Ti (25 vs 20, benign for FAI), Zn (6 vs 5). None of these meaningfully
   offset its much lower Fe/V/Ni/Ca.
6. **Net:** Group B carries **~1.7× less catalytic load** than Group A, both on the
   full index and on the high-confidence redox-metal subscore.""")

# ----------------------------------------------------------------- caveats
md(r"""## 5. Caveats and limitations (read before acting)

- **The CPI is a mechanistic heuristic, not measured kinetics.** There are no
  published Arrhenius constants for individual trace metals catalysing *FAI*
  specifically. The weights extrapolate from the formamide→HCN / ammoxidation
  literature and the one direct FAI datapoint (NiO, Min 2020). Treat the scores as
  a **relative ranking**, not an absolute rate prediction.
- **Bulk ppm ≠ surface activity.** These are *bulk* impurities in dense graphite.
  Most are locked in the carbon matrix; only the fraction exposed (and oxidised) at
  the hot gas–solid interface is catalytically available. High-purity isotropic
  graphite buries most of its impurity — which is exactly why bulk graphite is
  near-inert in the companion notebook despite tens of ppm of Fe/V.
- **Oxidation state and speciation matter.** The active phase is usually the *oxide*
  (Fe₂O₃, Cr₂O₃, V₂O₅, NiO). In FAI's reducing, iodide-rich, low-O₂ vapour the
  metals may instead form **iodides** (e.g. NiI₂, which Min 2020 shows is itself
  the decomposition driver) — a different but still catalytic pathway.
- **Temperature/atmosphere dependence.** Al₂O₃ catalyses formamide→HCN at
  500–590 °C *with air*, yet is the standard *inert* TGA crucible for FAI at
  ~260 °C in inert gas. Several weights (Al, Zn) are condition-dependent; here they
  are scored for the catalytic (hot-surface, trace-O₂) case.
- **Alkali may help, not hurt, the HCN channel** (BASF: alkali lowers HCN yield).
  They are scored low (0.3); a case could be made for scoring them at ~0.
- **CPI weights are adjustable.** They live in one dictionary in §2 — change any
  weight and re-run to test sensitivity. The A>B conclusion is robust to plausible
  re-weightings because it is driven by Fe, V and Ni, whose weights are the best
  supported.""")

# ----------------------------------------------------------------- recs
md(r"""## 6. Recommendations

1. **Prefer Group B** (2124, 2230, 2234, 2320, 2160, 2114, E+25, E+30) for any
   graphite part in the hot FAI vapour path — it carries ~1.7× less catalytic
   impurity load, driven by much lower Fe, V, Ni and Ca.
2. **Ask the supplier specifically for the V, Ni, Fe and Cr numbers** when grading
   lots — these four dominate the HCN-forming risk. A low *total* ash spec is not
   enough; a grade can be low-ash yet V/Ni-rich.
3. **Purify / bake the surface.** A high-vacuum bake-out and, where possible, a
   halogen-purified graphite grade (≤5 ppm total metals) removes most of the
   accessible catalytic metal. This matters far more than the bulk average.
4. **Barrier-coat if a metal-rich part is unavoidable.** Per the companion
   notebook, a dense Al₂O₃ / glassy-carbon / SiC layer hides Fe/Cr/Ni/V Lewis-acid
   sites; keep 316 SS out of the hot zone entirely.
5. **Watch for in-situ activation.** Iodide vapour etches and re-oxidises metal
   impurities over repeated runs, *creating* fresh catalytic sites — so a grade
   that starts marginal will get worse. Re-qualify after thermal cycling.""")

# ----------------------------------------------------------------- refs
md(r"""## 7. References

**FAI / formamidinium decomposition (primary):**
1. Latini, A. *et al.* *Thermodynamic and Kinetic Aspects of Formamidinium Lead
   Iodide Thermal Decomposition.* **J. Phys. Chem. C** 2021, 125, 22132.
   [doi:10.1021/acs.jpcc.1c06729](https://pubs.acs.org/doi/10.1021/acs.jpcc.1c06729) ·
   [`references/ref02_Latini2021_JPCC_FAPbI3.pdf`](../references/ref02_Latini2021_JPCC_FAPbI3.pdf)
2. Ferdani, D. W. *et al.* *Thermal degradation of formamidinium-based lead halide
   perovskites into sym-triazine and HCN.* **J. Mater. Chem. A** 2019, 7, 21801.
   [doi:10.1039/c9ta06058h](https://pubs.rsc.org/en/content/articlelanding/2019/ta/c9ta06058h) ·
   [`references/ref03_Ferdani2019_JMatChemA_HCN_triazine.pdf`](../references/ref03_Ferdani2019_JMatChemA_HCN_triazine.pdf)
3. Min, J. *et al.* *Bulk and interfacial decomposition of formamidinium iodide in
   contact with metal oxide (NiO, TiO₂).* **Mater. Adv.** 2020.
   [doi:10.1039/d0ma00624f](https://pubs.rsc.org/en/content/articlehtml/2020/ma/d0ma00624f) ·
   [`references/ref01_Min2020_MaterAdv_FAI_NiO.pdf`](../references/ref01_Min2020_MaterAdv_FAI_NiO.pdf)

**Metal-oxide catalysis of formamide → HCN (mechanistic basis for the CPI):**
4. Bond, H. A.; Scott, N. D. (DuPont). *Dehydration of Formamide to Produce
   Hydrocyanic Acid.* **US 2,042,451** (1936) — ZnO/MnO/Al₂O₃/Cr/Sn oxide catalysts;
   CuO → side reactions.
   [patent](https://patents.google.com/patent/US2042451/en) ·
   [`references/ref09_US2042451_DuPont_formamide.pdf`](../references/ref09_US2042451_DuPont_formamide.pdf)
5. Oehsen, U. v. *et al.* (BASF). *Cleavage of Formamide to Give Hydrocyanic Acid
   and Water.* **US 4,693,877** (1987) — Cr–Ni stainless steel & Fe-oxide/ZnO-on-
   silica; alkali lowers yield.
   [patent](https://patents.google.com/patent/US4693877A/en) ·
   [`references/ref08_US4693877_formamide_HCN.pdf`](../references/ref08_US4693877_formamide_HCN.pdf)
6. Further formamide → HCN catalyst patents (BASF). **US 2011/0033363 A1** and
   **US 2016/0052793 A1**.
   [`references/ref06_US20110033363A1_BASF_formamide_HCN.pdf`](../references/ref06_US20110033363A1_BASF_formamide_HCN.pdf) ·
   [`references/ref07_US20160052793A1_formamide_HCN.pdf`](../references/ref07_US20160052793A1_formamide_HCN.pdf)
7. *Catalytic dehydration of formamide over an oxide-coated heated surface*
   (Al/Mn/Cr/Sn/Zn oxide layers). **US 4,693,877** and the oxide-coating teaching in
   [US 4,693,877](https://patents.google.com/patent/US4693877A/en) ·
   [`references/ref08_US4693877_formamide_HCN.pdf`](../references/ref08_US4693877_formamide_HCN.pdf)

**Ammoxidation → HCN (V, Fe red-flag basis):**
8. Grasselli, R. K. *Fundamental Principles of Selective Heterogeneous Oxidation
   Catalysis.* **Top. Catal.** 2002, 21, 79 — vanadia/Mo ammoxidation principles.
9. Fe–Mo-oxide methanol ammoxidation to HCN (>98 % conversion, >90 % HCN
   selectivity) — representative ammoxidation-to-HCN chemistry.

**Mineral / oxide catalysis of HCN chemistry (context for Mg, Si, Ca):**
10. *Forsterite (Mg₂SiO₄)-catalysed HCN polymerisation*, 2025 (PMC11849040) ·
    [`references/ref32_Forsterite_HCN_polymerization_PMC11849040.pdf`](../references/ref32_Forsterite_HCN_polymerization_PMC11849040.pdf)

**Companion notebooks (this repo):**
11. [FAI_decomposition_catalysis_by_construction_materials.ipynb](FAI_decomposition_catalysis_by_construction_materials.ipynb)
    — 316 SS vs graphite vs SiC surface catalysis and coatings.
12. [FAI_time_dependence_decomposition_kinetics.ipynb](FAI_time_dependence_decomposition_kinetics.ipynb),
    [FAI_kinetics_extended_analysis.ipynb](FAI_kinetics_extended_analysis.ipynb),
    [FAI_kinetics_extended_analysis_further_carrier_gas.ipynb](FAI_kinetics_extended_analysis_further_carrier_gas.ipynb).

*The full reference manifest (33 entries, with the paywalled set) is in*
[`references/README.md`](../references/README.md).""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "base", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}
out_path = "../notebooks/FAI_impurity_catalysis_analysis.ipynb"
with open(out_path, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print(f"wrote {out_path} with {len(cells)} cells")
