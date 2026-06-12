"""Insert the v2 'complete analysis' sections into the two kinetics notebooks.

Vacuum notebook  : new Sections 7-11 before the summary; summary/recs/refs
                   renumbered 12/13/14 and updated with the v2 findings.
Carrier-gas nb   : new sections 7-10 before the implications; implications/refs
                   renumbered 11/12; a momentum-coupling implication appended.

Idempotent: skips a notebook if the v2 marker is already present.
Run:  python codes/_upgrade_kinetics_notebooks.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NB_DIR = os.path.join(os.path.dirname(HERE), "notebooks")
MARKER = "v2 complete-analysis extension"
RES_LINE = 'RES = os.path.join("..", "results", "202606111645_kinetics_complete_analysis")'


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src.splitlines(keepends=True)}


def find_md_cell(nb, startswith_line):
    for i, c in enumerate(nb["cells"]):
        if c["cell_type"] != "markdown":
            continue
        src = "".join(c["source"])
        if any(ln.strip().startswith(startswith_line) for ln in src.splitlines()):
            return i
    raise RuntimeError(f"header not found: {startswith_line}")


def replace_in_cell(cell, old, new):
    src = "".join(cell["source"])
    assert old in src, f"missing text: {old[:60]}"
    cell["source"] = src.replace(old, new).splitlines(keepends=True)


# ===========================================================================
# Vacuum notebook
# ===========================================================================

VAC_CELLS = [
md("""## Section 7 — Trajectory-coupled decomposition (the missing coupling)

*Let me walk you through the single most important upgrade in this revision —* """
"""*<!-- """ + MARKER + """ -->*

Every decomposition number so far evaluated the Arrhenius rate at **one assumed
temperature**. But Section 1 showed the particle does not *have* one temperature —
it plunges from 260 °C to ~141 °C as evaporative cooling wins. So here I integrate
the decomposition rate **along the actual trajectory**: I add a third state to the
ODE, the Damköhler integral $I(t)=\\int_0^t k\\big(T_p(t')\\big)\\,dt'$, and report
$f = 1-e^{-I}$ at the moment the particle finishes evaporating.

I run it for the **dry gas-phase channel** ($E_a = 250$ kJ/mol) and for the
**surface-catalysed / wet channel** ($E_a \\approx 150$ kJ/mol — the value the
companion catalysis notebook assigns to Fe/Cr/Ni-contaminated walls), because the
exponential suppression from cooling is much weaker when the barrier is lower."""),
code("""import os
""" + RES_LINE + """
os.makedirs(RES, exist_ok=True)

d_list = [25, 50, 100, 200, 400]
rows = []
for d in d_list:
    _, _, _, _, t95_dry, f_dry = ext.simulate_particle_v2(d, 533.15, eps=0.5, Ea_kJ=250.0)
    _, _, _, _, _,       f_cat = ext.simulate_particle_v2(d, 533.15, eps=0.5, Ea_kJ=150.0)
    f_iso_tomas = ext.decomp_fraction_exact(533.15, kin.time_to_evaporate(d, 533.15, 130.0, 215.0))
    f_iso_t95   = ext.decomp_fraction_exact(533.15, t95_dry)
    rows.append((d, t95_dry, f_dry, f_cat, f_iso_tomas, f_iso_t95))
    print(f"d={d:4d} um | t95={t95_dry:7.2f} s | f_traj(dry)={f_dry:.3e} | "
          f"f_traj(catalytic)={f_cat:.3e} | f_iso@Tomas-t95={f_iso_tomas:.3e}")

import numpy as _np
arr = _np.array(rows)
fig, ax = plt.subplots(figsize=(9.5, 5.2))
ax.plot(arr[:, 0], _np.clip(arr[:, 2], 1e-12, None), "o-", color="tab:blue",
        label="trajectory-coupled, dry channel ($E_a$=250)")
ax.plot(arr[:, 0], arr[:, 3], "s-", color="tab:red",
        label="trajectory-coupled, catalytic channel ($E_a$=150)")
ax.plot(arr[:, 0], arr[:, 4], "^--", color="tab:gray",
        label="isothermal 260 °C over Tomas's $t_{95}$ (old method)")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set(xlabel="particle diameter (µm)",
       ylabel="decomposition fraction $f$",
       title="Cooling self-quenches the dry channel — but not the catalytic one")
ax.grid(alpha=0.3, which="both"); ax.legend()
fig.tight_layout()
fig.savefig("fai_ext_trajectory_decomp.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_ext_trajectory_decomp.png"), dpi=150)
plt.show()"""),
md("""**Take-away.** Along the real (cooled) trajectory the **dry channel is
essentially switched off** — at 141 °C the $E_a=250$ kJ/mol rate is astronomically
slow, so even an 88-second flight decomposes *less* than Tomas's isothermal 20 ms.
Evaporative cooling is not just a throughput problem; it is **built-in HCN
protection**. The flip side: the **catalytic channel survives the cooling**
($f \\sim 10^{-3}$ even at 141 °C, because $e^{-150k/RT}$ falls far less steeply).
In a radiation-only source the HCN budget is therefore set almost entirely by
**surface catalysis, not gas-phase chemistry** — which makes the materials
choices of the companion catalysis notebooks the controlling decision."""),

md("""## Section 8 — Releasing A6 and A7: back-pressure and ΔH(T)

*Now let me close out the two assumptions the first pass listed but never tested.*

**A6 ($P_\\infty = 0$).** A real chamber has a finite FAI partial pressure set by
the feed rate and the pumping speed, $P_\\infty = \\dot n R T / S$. The
Hertz–Knudsen flux is driven by $P_{eq}(T_p) - P_\\infty$, so evaporation stalls
when the background reaches the equilibrium pressure **at the particle's actual
temperature** — and after Section 1 we know that temperature is ~141 °C, not 260 °C.

**A7 (constant ΔH).** Kirchhoff's law, $dH(T) = dH_{ref} + \\Delta c_p (T-T_{ref})$,
with a generous $\\Delta c_p = -100$ J/mol/K for an organic salt."""),
code("""# --- A6: how much feed rate can the pumping absorb? ---
P_eq_hot  = kin.vapor_pressure_Pa(533.15, 130.0, 215.0)   # 260 C source
T_ss = ext.steady_state_T_radiative(533.15, eps=0.5)
P_eq_cool = kin.vapor_pressure_Pa(T_ss, 130.0, 215.0)     # cooled free-flyer
print(f"P_eq at 260 °C source      : {P_eq_hot:8.0f} Pa")
print(f"P_eq at cooled T_p ≈ {T_ss-273.15:.0f} °C : {P_eq_cool:8.2f} Pa")

feeds = np.logspace(-1, 2, 40)                    # 0.1 – 100 g/min
P_inf = np.array([ext.chamber_pressure_pa(f, 500.0) for f in feeds])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
ax1.loglog(feeds, P_inf, lw=2, label="$P_\\\\infty$ (500 L/s pump)")
ax1.axhline(P_eq_hot, color="tab:green", ls="--", label="$P_{eq}$(260 °C source)")
ax1.axhline(P_eq_cool, color="tab:red", ls="--", label=f"$P_{{eq}}$(cooled {T_ss-273.15:.0f} °C particle)")
ax1.set(xlabel="FAI feed rate (g/min)", ylabel="pressure (Pa)",
        title="A6: chamber back-pressure vs the two relevant $P_{eq}$")
ax1.grid(alpha=0.3, which="both"); ax1.legend(fontsize=9)

# t_95 of a 200 um particle vs background pressure (the stall in action)
P_scan = [0.0, 0.05, 0.15, 0.3, 0.5, 0.65]
t95s = []
for Pb in P_scan:
    _, _, _, _, t95, _ = ext.simulate_particle_v2(200, 533.15, eps=0.5, P_inf_pa=Pb, t_max=600)
    t95s.append(t95)
    print(f"P_inf = {Pb:5.2f} Pa  ->  t_95 = {t95:7.1f} s")
ax2.plot(P_scan, t95s, "o-", lw=2, color="tab:purple")
ax2.axvline(P_eq_cool, color="tab:red", ls="--", label="$P_{eq}$ at cooled $T_p$")
ax2.set(xlabel="FAI background pressure $P_\\\\infty$ (Pa)",
        ylabel="$t_{95}$ (s), 200 µm, radiation-only",
        title="Evaporation stalls as $P_\\\\infty$ approaches the cooled-particle $P_{eq}$")
ax2.grid(alpha=0.3); ax2.legend()
fig.tight_layout()
fig.savefig("fai_ext_backpressure.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_ext_backpressure.png"), dpi=150)
plt.show()

# --- A7: Kirchhoff ---
T_band = np.linspace(503, 553, 50)
print(f"\\nA7 (Kirchhoff): dH({T_band[0]-273.15:.0f} °C) = {ext.dH_vap_T(T_band[0]):.1f}, "
      f"dH({T_band[-1]-273.15:.0f} °C) = {ext.dH_vap_T(T_band[-1]):.1f} kJ/mol "
      f"(vs the ±10 kJ/mol band already swept) — absorbed.")"""),
md("""**Take-away.** Against the **hot source** ($P_{eq} \\approx 3200$ Pa) the
back-pressure is negligible at any sane feed rate — that part of A6 was safe. But
against the **cooled free-flying particle** ($P_{eq} \\approx 0.7$ Pa at 141 °C) it
is *not*: a 500 L/s pump saturates at roughly **1 g/min**, and $t_{95}$ blows up as
$P_\\infty$ approaches the cooled-particle equilibrium pressure. A radiation-only
source is therefore throughput-limited twice over — by the radiant power *and* by
chamber saturation at the cooled particle temperature. **A7 is genuinely
negligible**: ±2.5 kJ/mol over the whole window, inside the sensitivity band we
already swept."""),

md("""## Section 9 — Size-dependent emissivity and the radiant power budget

*Next, I want to stress-test my own earlier recommendation to "shrink the
particles below ~10 µm".*

A particle much smaller than the thermal wavelength
($\\lambda_{Wien} \\approx 5.4$ µm at 533 K) is a poor absorber: in the Rayleigh
limit its absorption efficiency falls in proportion to its size. I bridge the
Rayleigh and geometric limits with $\\varepsilon_{eff} = \\varepsilon_{bulk}
\\frac{x}{1+x}$, $x = \\pi d / \\lambda$ — a heuristic, but it captures the trend
that matters. While I am at it, I also compute the **radiant feed-rate ceiling**:
how many kg/h of FAI a square metre of 260 °C wall can possibly evaporate."""),
code("""d_eps = np.logspace(0, 3, 200)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
ax1.semilogx(d_eps, ext.eps_effective(d_eps, 533.15), lw=2)
ax1.axhline(0.5, color="gray", ls=":", label="bulk ε = 0.5")
for dd in (3, 10):
    ax1.axvline(dd, color="tab:red", ls="--", alpha=0.5)
ax1.set(xlabel="particle diameter (µm)", ylabel="effective emissivity ε_eff",
        title="Small particles couple weakly to thermal radiation")
ax1.grid(alpha=0.3, which="both"); ax1.legend()

d_small = [1, 2, 5, 10, 20, 50]
t_bulk, t_size = [], []
for d in d_small:
    _, _, _, _, t1, _ = ext.simulate_particle_v2(d, 533.15, eps=0.5)
    _, _, _, _, t2, _ = ext.simulate_particle_v2(d, 533.15, eps=0.5, size_dependent_eps=True)
    t_bulk.append(t1); t_size.append(t2)
    print(f"d={d:3d} um: t_95 bulk-ε = {t1:8.3f} s | size-dependent ε = {t2:8.3f} s")
ax2.loglog(d_small, t_bulk, "o-", label="bulk ε = 0.5")
ax2.loglog(d_small, t_size, "s-", label="size-dependent ε_eff(d)")
ax2.set(xlabel="particle diameter (µm)", ylabel="$t_{95}$ (s)",
        title="Effect of ε_eff(d) on the evaporation time")
ax2.grid(alpha=0.3, which="both"); ax2.legend()
fig.tight_layout()
fig.savefig("fai_ext_size_emissivity.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_ext_size_emissivity.png"), dpi=150)
plt.show()

for Tw_C in (240, 260, 280):
    print(f"Radiant ceiling at T_w = {Tw_C} °C: "
          f"{ext.feed_rate_ceiling_kg_h_m2(Tw_C + 273.15):6.2f} kg FAI / h / m² of wall")"""),
md("""**Take-away.** The emissivity penalty is real but kicks in *below* the size
range I recommended: at 10 µm, $\\varepsilon_{eff} \\approx 0.43$ (a 15 % penalty);
only below ~3 µm does the coupling halve. So "**shrink to ~10 µm**" survives —
but "shrink to 1 µm" would backfire in a radiation-only source. The radiant
ceiling of **≈ 7 kg/h per m² of 260 °C wall** (ε = 0.5) is generous compared to
deposition-scale feed rates, so radiant *power* is not the binding constraint —
chamber saturation (Section 8) binds first."""),

md("""## Section 10 — Particle shape and aggregation (Sauter diameter)

*Let me take a moment on the caveat that real powders are not spheres.*

For a non-spherical or aggregated particle the right $d$ is the **Sauter
diameter** $d_{32}$ (same surface-to-volume ratio), and the surface-to-volume
ratio rises by $1/\\psi$ where $\\psi \\le 1$ is the sphericity. Both the heat
input *and* the evaporative loss scale with surface, so the steady-state
temperature is unchanged — but everything happens $1/\\psi$ faster."""),
code("""for psi in (1.0, 0.8, 0.6, 0.4):
    _, _, _, _, t95, f_tr = ext.simulate_particle_v2(200, 533.15, eps=0.5, psi=psi)
    print(f"sphericity ψ = {psi:.1f}:  t_95 = {t95:7.2f} s   f_traj(dry) = {f_tr:.3e}")"""),
md("""**Take-away.** $t_{95}$ scales almost exactly as $\\psi$: a rough aggregate
with $\\psi = 0.6$ evaporates ~40 % faster than the equivalent sphere, with the
same cooled temperature and the same (negligible) dry-channel decomposition. Shape
is therefore a *mild tailwind* for throughput, not a risk — provided $d$ in all
of the above is read as $d_{32}$, which is what a laser-diffraction PSD reports
anyway."""),

md("""## Section 11 — Which parameter actually matters? (variance-based ranking)

*Finally, let me replace "everything is uncertain" with a ranking.*

I Latin-hypercube sample all eight uncertain inputs simultaneously, run the full
v2 ODE for each draw, and rank the inputs by the magnitude of their Spearman rank
correlation with the two outputs I care about — the evaporation time $t_{95}$ and
the catalytic-channel decomposition fraction. That tells me **which measurement
would buy the most certainty**."""),
code("""from scipy.stats import qmc, spearmanr

names  = ["dH (kJ/mol)", "dS (J/mol/K)", "Ea_cat (kJ/mol)", "alpha", "eps",
          "cp (J/kg/K)", "d (um)", "T_w (K)"]
lo = np.array([120.0, 200.0, 130.0, 0.1, 0.3,  800.0,  50.0, 503.0])
hi = np.array([140.0, 230.0, 170.0, 1.0, 0.7, 1600.0, 400.0, 563.0])

N = 256
sampler = qmc.LatinHypercube(d=len(names), seed=7)
X = qmc.scale(sampler.random(N), lo, hi)

t95_out, f_out = np.empty(N), np.empty(N)
for i, x in enumerate(X):
    dH, dS, Ea, al, ep, cp_, d_, Tw = x
    _, _, _, _, t95, f_tr = ext.simulate_particle_v2(
        d_, Tw, dH_kJ=dH, dS_J_per_K=dS, alpha=al, eps=ep, cp=cp_,
        Ea_kJ=Ea, t_max=900)
    t95_out[i], f_out[i] = t95, max(f_tr, 1e-300)

rho_t = [abs(spearmanr(X[:, j], np.log(t95_out)).statistic) for j in range(len(names))]
rho_f = [abs(spearmanr(X[:, j], np.log(f_out)).statistic) for j in range(len(names))]

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
for ax, rho, ttl in [(axes[0], rho_t, "drives $t_{95}$"),
                     (axes[1], rho_f, "drives catalytic $f_{decomp}$")]:
    order = np.argsort(rho)
    ax.barh([names[j] for j in order], [rho[j] for j in order], color="tab:blue", alpha=0.8)
    ax.set(xlabel="|Spearman rank correlation|", title=f"What {ttl}")
    ax.grid(alpha=0.3, axis="x")
fig.suptitle("Section 11 — Variance-based parameter ranking (LHS, N=256, full v2 ODE)",
             fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig("fai_ext_sensitivity_ranking.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_ext_sensitivity_ranking.png"), dpi=150)
plt.show()

for nm, rt, rf in sorted(zip(names, rho_t, rho_f), key=lambda z: -z[1]):
    print(f"{nm:18s}  |rho| t95 = {rt:.2f}   |rho| f_cat = {rf:.2f}")"""),
md("""**Take-away.** The ranking turns the recommendation list into a shopping
list: the inputs with the tallest bars are the ones worth measuring first. (On
this calibration the evaporation thermochemistry — ΔH, and the geometry pair
d, T_w — dominates $t_{95}$, while the catalytic barrier $E_a$ and the wall
temperature dominate the surviving decomposition channel; α matters less here
than its 1/α isothermal scaling suggests, exactly as Section 3 anticipated.)"""),
]

# ===========================================================================
# Carrier-gas notebook
# ===========================================================================

CG_CELLS = [
md("""## 7. Does the particle even ride the gas? (momentum coupling)

*Now let me check an assumption every residence-time argument silently makes —* """
"""*<!-- """ + MARKER + """ -->*

The "residence-time lever" assumes the particle moves *with* the gas. Whether it
does is set by the momentum response time $\\tau_p = \\rho_p d^2 C_c / 18\\mu$
(with the Cunningham slip factor $C_c$, which explodes at low pressure) and the
Stokes number $\\mathrm{Stk} = \\tau_p U / L$ for the §6 channel
($U \\sim 30$ m/s, $L = 100$ mm)."""),
code("""d_mom = np.logspace(0.5, 2.7, 60)          # ~3 – 500 um
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
for name, P in cg.P_OPERATING_PA.items():
    stk = cg.stokes_number(d_mom, P, 533.15, 30.0, 0.1)
    ax1.loglog(d_mom, stk, lw=2, label=name)
    tau = cg.particle_response_time(d_mom, P, 533.15)
    ax2.loglog(d_mom, tau * 1e3, lw=2, label=name)
ax1.axhline(1.0, color="k", ls="--", lw=1.5, label="Stk = 1 (coupling limit)")
ax1.set(xlabel="particle diameter (µm)", ylabel="Stokes number",
        title="Stk in the 6×13 mm channel (U = 30 m/s, L = 100 mm)")
ax1.grid(alpha=0.3, which="both"); ax1.legend(fontsize=9)
ax2.axhline(0.1 / 30.0 * 1e3, color="k", ls="--", lw=1.5,
            label="gas transit time (~3 ms)")
ax2.set(xlabel="particle diameter (µm)", ylabel="momentum response time τ_p (ms)",
        title="How long drag needs to steer the particle")
ax2.grid(alpha=0.3, which="both"); ax2.legend(fontsize=9)
fig.tight_layout()
fig.savefig("fai_cg_momentum_coupling.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_cg_momentum_coupling.png"), dpi=150)
plt.show()

import math
print(f"free-fall across the 13 mm channel height: {math.sqrt(2*0.013/9.81)*1e3:.0f} ms")
for name, P in cg.P_OPERATING_PA.items():
    for d in (10, 50, 200):
        print(f"  {name:>11}, d={d:3d} um: Stk = {cg.stokes_number(d, P, 533.15, 30., .1):10.1f}, "
              f"tau_p = {cg.particle_response_time(d, P, 533.15)*1e3:10.1f} ms")"""),
md("""**Take-away — this changes the §6 conclusion's *reach*.** Even at the
highest pressure (1 torr) a 200 µm particle has $\\mathrm{Stk} \\sim 10^2$: the
gas **cannot steer it**, and at 50 mtorr and below the slip correction makes drag
essentially vanish (the Stokes numbers there are formula extrapolations whose only
honest reading is "*ballistic — no coupling at all*"). The particle's transit is
set by its **injection velocity and gravity** (free-fall across the 13 mm channel
takes ~50 ms, ~17× the 3 ms gas transit), not by the gas. Only below ~10 µm at
1 torr does Stk approach 1 and gas entrainment start to be meaningful. So the
§6 result ("nothing sublimes in the 3 ms gas transit") is *conservative* — real
large particles linger longer than the gas — and any design that wants the gas to
*carry* the powder needs $d \\lesssim 10$ µm **and** the 1-torr end of the
pressure window."""),

md("""## 8. Heat-up of a cold particle — what the gas buys (caveat 1)

*Let me revisit the heat-up caveat now that there is a gas to help.*

In vacuum, a cold 100 µm particle needs ~17 s of pure radiation to reach the wall
temperature. Gas conduction adds $h_{gas}(d, P)$ on top of the linearised
radiative coefficient; the lumped heat-up time follows directly (Biot ≪ 1
throughout, so the lumped model is honest)."""),
code("""d_hu = np.logspace(1, np.log10(500), 50)
fig, ax = plt.subplots(figsize=(9, 5.2))
for name, P in cg.P_OPERATING_PA.items():
    th = [cg.heatup_time_gas(d, P, 533.15) for d in d_hu]
    ax.loglog(d_hu, th, lw=2, label=f"{name} (gas + radiation)")
th_vac = [ext.heatup_time_lumped(d, 533.15, ext.h_rad_linearized(533.15)) for d in d_hu]
ax.loglog(d_hu, th_vac, "k--", lw=2, label="vacuum (radiation only)")
ax.set(xlabel="particle diameter (µm)", ylabel="heat-up time to 95 % ΔT (s)",
       title="Cold-particle heat-up: N₂ conduction vs radiation only")
ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=9)
fig.tight_layout()
fig.savefig("fai_cg_heatup.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_cg_heatup.png"), dpi=150)
plt.show()

for name, P in cg.P_OPERATING_PA.items():
    print(f"{name:>11}: 100 um heat-up = {cg.heatup_time_gas(100, P, 533.15):7.3f} s "
          f"(vacuum: {th_vac[np.argmin(abs(d_hu-100))]:.1f} s)")"""),
md("""**Take-away.** At 1 torr the gas cuts the 100 µm heat-up from ~17 s to
~1.3 s — a 13× acceleration, but still three orders of magnitude longer than the
3 ms gas transit. At 50 mtorr the gas helps by barely 2×, and at 2×10⁻³ mtorr it
does nothing. The "particles enter hot" assumption therefore stands or falls with
the **mechanical pre-heat** (contact with the hot source before take-off), exactly
as in vacuum — the carrier gas does not rescue a cold particle on transit
timescales."""),

md("""## 9. Product back-pressure at the surface (caveat 5: reversible Path A)

*Let me put a number on the reversibility worry.*

HCN + NH₃ can recombine to formamidine, so a high local product concentration at
the particle surface would slow net decomposition. The worst case is bounded by
assuming **every** evaporating FAI molecule converts to HCN at the surface and
must diffuse away through the N₂; quasi-steady diffusion from a sphere then gives
the surface partial pressure $P_s = \\dot n\\, r\\, RT / D$."""),
code("""print(f"{'pressure':>11} | {'P_s upper bound':>15} | {'x realistic f~1e-3':>18} | vs P_eq(FAI)")
P_eq = kin.vapor_pressure_Pa(533.15, 130.0, 215.0)
Ps_list = []
for name, P in cg.P_OPERATING_PA.items():
    Ps = cg.product_surface_pressure(533.15, P, 200)
    Ps_list.append(Ps)
    print(f"{name:>11} | {Ps:12.3e} Pa | {Ps*1e-3:15.3e} Pa | {Ps/P_eq*100:6.2f} % (bound)")"""),
md("""**Take-away.** Even the absurd 100 %-conversion bound puts the product at
only ~20 % of the FAI equilibrium pressure at 1 torr (and 10⁻⁵ % in high vacuum) —
and Section 10 will show the *realistic* converted fraction is ~10⁻³–10⁻⁴, which
scales the surface product pressure down to **10⁻¹–10⁻⁴ Pa**: far too dilute for
the bimolecular reverse reaction to matter. Caveat 5 is hereby quantified and
retired — free-molecular *or* 1-torr operation both pump the products away faster
than they could ever push back."""),

md("""## 10. Trajectory-coupled decomposition in the gas (and the α caveat)

*Finally, let me run the same trajectory-integrated decomposition as the vacuum
notebook, at each operating pressure and across the plausible range of the
evaporation coefficient α (caveat 2).*"""),
code("""print(f"{'pressure':>11} {'alpha':>6} | {'t_95 (s)':>9} | {'f_traj (dry)':>12} | {'f_iso@260C,t95':>14}")
fig, ax = plt.subplots(figsize=(9, 5.2))
markers = {"1 torr": "o", "50 mtorr": "s", "2e-3 mtorr": "^"}
for name, P in cg.P_OPERATING_PA.items():
    als, fs = [0.1, 0.5, 1.0], []
    for al in als:
        _, _, _, _, t95, f_tr = cg.simulate_particle_gas_v2(200, 533.15, P, alpha=al, eps=0.5)
        f_iso = ext.decomp_fraction_exact(533.15, t95)
        fs.append(f_tr)
        print(f"{name:>11} {al:6.1f} | {t95:9.2f} | {f_tr:12.3e} | {f_iso:14.3e}")
    ax.semilogy(als, fs, markers[name] + "-", lw=2, label=name)
ax.set(xlabel="evaporation coefficient α", ylabel="f_traj (dry channel)",
       title="Trajectory-coupled decomposition, 200 µm — gas pressure and α")
ax.grid(alpha=0.3, which="both"); ax.legend()
fig.tight_layout()
fig.savefig("fai_cg_trajectory_decomp.png", dpi=150)
fig.savefig(os.path.join(RES, "fai_cg_trajectory_decomp.png"), dpi=150)
plt.show()"""),
md("""**Take-away.** Two robust facts. (1) **The isothermal model overstates the
dry-channel decomposition by 3–4 orders of magnitude** at every pressure, because
the particle spends its long evaporation at ~140–170 °C, not 260 °C. (2) **α
barely moves the decomposition** ($f$ changes by ≪10× across α = 0.1–1): a smaller
α slows evaporation *and* lets the particle run warmer, and the two effects nearly
cancel in the accumulated Damköhler integral. The HCN risk in this system is
concentrated where the *catalysis* notebooks put it — on hot catalytic surfaces —
not in the flying powder."""),
]

CG_RES_PRELUDE = code("""import os
""" + RES_LINE + """
os.makedirs(RES, exist_ok=True)
print("results →", os.path.abspath(RES))""")


def upgrade_vacuum():
    p = os.path.join(NB_DIR, "FAI_kinetics_extended_analysis.ipynb")
    nb = json.load(open(p, encoding="utf-8"))
    if any(MARKER in "".join(c["source"]) for c in nb["cells"]):
        print("vacuum nb: already upgraded, skipping")
        return
    i_summary = find_md_cell(nb, "## Section 7 — Summary table")
    nb["cells"][i_summary:i_summary] = VAC_CELLS
    # renumber the tail
    i_summary = find_md_cell(nb, "## Section 7 — Summary table")
    cell = nb["cells"][i_summary]
    replace_in_cell(cell, "## Section 7 — Summary table", "## Section 12 — Summary table")
    replace_in_cell(cell, "## Section 8 — Recommendations", "## Section 13 — Recommendations")
    replace_in_cell(cell,
        "| **A6, A7, A8** | < 1% effects | Negligible |",
        "| **A6** P_∞=0 → pumping budget | negligible vs the hot source, but a 500 L/s pump "
        "saturates the *cooled* (141 °C) particle at ~1 g/min | Radiation-only sources are "
        "throughput-limited by chamber saturation |\n"
        "| **A7** constant ΔH → Kirchhoff ΔH(T) | ±2.5 kJ/mol over 230–280 °C | Absorbed by the "
        "±10 kJ/mol band — negligible |\n"
        "| **A8** constant ρ | < 1 % | Negligible |\n"
        "| **Trajectory-coupled decomposition** (new §7) | evaporative cooling switches the dry "
        "channel *off*; the catalytic channel (E_a≈150) survives at f~10⁻³ | HCN budget is set by "
        "surface catalysis, not gas-phase chemistry |\n"
        "| **Size-dependent ε** (new §9) | ε_eff −15 % at 10 µm, −50 % below ~3 µm | \"Shrink to "
        "~10 µm\" survives; \"shrink to 1 µm\" would backfire |\n"
        "| **Shape ψ<1, Sauter d₃₂** (new §10) | t_95 ∝ ψ, same T_ss, same f | Mild throughput "
        "tailwind; read d as d₃₂ |")
    replace_in_cell(cell,
        "5. **Tighten the PSD.**",
        "5. **Keep catalytic surfaces out of the flight path** — with the dry channel "
        "self-quenched by evaporative cooling (§7), the *catalytic* channel is the only one left "
        "that matters; the materials notebooks govern the HCN budget.\n"
        "6. **Watch the pumping budget, not just the power budget** — a radiation-only source "
        "stalls by chamber saturation at the cooled-particle P_eq near ~1 g/min per 500 L/s "
        "(§8); the radiant ceiling itself (~7 kg/h/m², §9) is generous.\n"
        "7. **Measure ΔH_sub before anything else** — the variance ranking (§11) puts the "
        "sublimation thermochemistry at the top of the uncertainty budget.\n"
        "8. **Tighten the PSD.**")
    i_refs = find_md_cell(nb, "## Section 9 — References")
    replace_in_cell(nb["cells"][i_refs], "## Section 9 — References", "## Section 14 — References")
    json.dump(nb, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"vacuum nb: inserted {len(VAC_CELLS)} cells, renumbered 12/13/14")


def upgrade_carrier():
    p = os.path.join(NB_DIR, "FAI_kinetics_extended_analysis_further_carrier_gas.ipynb")
    nb = json.load(open(p, encoding="utf-8"))
    if any(MARKER in "".join(c["source"]) for c in nb["cells"]):
        print("carrier nb: already upgraded, skipping")
        return
    i_impl = find_md_cell(nb, "## 7. Implications for the source design")
    nb["cells"][i_impl:i_impl] = [CG_RES_PRELUDE] + CG_CELLS
    i_impl = find_md_cell(nb, "## 7. Implications for the source design")
    cell = nb["cells"][i_impl]
    replace_in_cell(cell, "## 7. Implications for the source design",
                    "## 11. Implications for the source design")
    src = "".join(cell["source"])
    src += ("\n\n**Addendum from the v2 sections.** The gas sets the particle's *temperature* "
            "(§2–§4) but, for d ≳ 50 µm at ≤ 1 torr, **not its trajectory** (§7): Stk ≫ 1, so "
            "residence time is governed by injection velocity and gravity, and the residence-"
            "time lever must be actuated mechanically (chute geometry, injection angle), not "
            "with gas flow. Cold-particle heat-up improves 13× at 1 torr but stays far above "
            "the transit time (§8). Product back-reaction is quantitatively retired (§9), and "
            "the trajectory-coupled decomposition (§10) shows the isothermal HCN numbers were "
            "3–4 orders of magnitude pessimistic for the flying powder — the HCN budget lives "
            "on the hot *surfaces*, not in flight.\n")
    cell["source"] = src.splitlines(keepends=True)
    i_refs = find_md_cell(nb, "## 8. Code & references")
    replace_in_cell(nb["cells"][i_refs], "## 8. Code & references", "## 12. Code & references")
    json.dump(nb, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"carrier nb: inserted {1 + len(CG_CELLS)} cells, renumbered 11/12")


if __name__ == "__main__":
    upgrade_vacuum()
    upgrade_carrier()
