"""One-shot builder for FAI_kinetics_extended_analysis_further_carrier_gas.ipynb.

Assembles the notebook with nbformat so the JSON is always valid, then the
caller executes it with nbconvert. This builder is disposable (kept in codes/
for reproducibility, but the notebook is the real deliverable).
"""
import nbformat as nbf
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell

RESULTS_SUBDIR = "202606031717_carrier_gas_extension"

nb = new_notebook()
cells = []
md = lambda s: cells.append(new_markdown_cell(s))
code = lambda s: cells.append(new_code_cell(s))

# ---------------------------------------------------------------- title
md(r"""# Reza Nazari ; Swift Solar ; 6/3/2026

# FAI kinetics with an N$_2$ carrier gas — does the gas keep the particle hot?

**A complementary, self-contained study** that sits alongside
[FAI_kinetics_extended_analysis.ipynb](FAI_kinetics_extended_analysis.ipynb) and
[FAI_time_dependence_decomposition_kinetics.ipynb](FAI_time_dependence_decomposition_kinetics.ipynb)
without modifying or depending on either — it asks a different question (the role
of the **carrier gas**) and can be read on its own.

For context, one useful reference point from the companion vacuum study: a
*free-flying* FAI particle in **pure vacuum** cannot hold the source temperature,
because evaporation carries off latent heat (~6 MW/m$^2$) far faster than
radiation (~2 kW/m$^2$) can re-supply it; the particle self-cools to ~141 °C and
the 200 µm / 260 °C evaporation time stretches from the isothermal **20 ms** to
**~88 s**. The natural next question — answered *here* — is whether the **N$_2$
carrier gas the real source actually uses** changes that picture.

This notebook models the actual operating environment:

| Operating condition | Value |
|---|---|
| Carrier gas | **N$_2$** |
| Gas temperature $T_g$ | **260 °C** (533 K) |
| Wall temperature $T_w$ | **250–260 °C** (≈ $T_g$) |
| System pressure (sweep) | **1 torr → 50 mtorr → 2×10$^{-3}$ mtorr** |
| Flow channel | rectangular **6 mm × 13 mm**, **~100 mm** long, centre-fed comb manifold |
| Channel pressure (CFD) | **~0.36–0.81 torr** (inlet → finger tips) |

The question: **does the N$_2$ carrier gas, by conducting heat to the particle,
rescue Tomas's isothermal assumption — or does the particle still cool?**

## Headline answer

**No — not at these pressures.** Across 1 torr down to 2×10$^{-3}$ mtorr the gas
is in the *transition / free-molecular* regime, where its heat-conduction
coefficient is small and **pressure-limited**. Even at the highest pressure
(1 torr) the particle only warms from ~141 °C (vacuum) to ~168 °C — still ~90 °C
below the 260 °C source — and the evaporation time only improves from ~88 s to
~11 s. To genuinely restore isothermal behaviour you need either **near-continuum
pressure** (≫ 1 torr) or, better, **direct conductive contact** (effusion cell /
heated tray / packed tube). The free-flying-in-low-pressure-N$_2$ configuration is
still firmly in the *incomplete-sublimation* regime.""")

# ---------------------------------------------------------------- setup
code(r"""import sys, os
sys.path.insert(0, "../codes")

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

import fai_decomposition_kinetics as kin       # Tomas baseline (isothermal, alpha=1)
import fai_kinetics_extended as ext            # vacuum energy balance (1st extension)
import fai_kinetics_carrier_gas as cg          # N2 carrier-gas physics (this notebook)

# Results folder for this feature (project convention: results/YYYYMMDDHHMM_<desc>/)
RESULTS_DIR = os.path.join("..", "results", "%s")
os.makedirs(RESULTS_DIR, exist_ok=True)
def save(fig, name):
    fig.savefig(name, dpi=150, bbox_inches="tight")                       # next to notebook
    fig.savefig(os.path.join(RESULTS_DIR, name), dpi=150, bbox_inches="tight")  # results/

T_W = 533.15   # 260 C walls
T_G = 533.15   # 260 C gas (same as walls, per the operating conditions)

P_CASES = [("1 torr",      1.0   * cg.TORR_TO_PA,  "tab:red"),
           ("50 mtorr",    50.0  * cg.MTORR_TO_PA, "tab:orange"),
           ("2e-3 mtorr",  2e-3  * cg.MTORR_TO_PA, "tab:blue")]
for name, P, _ in P_CASES:
    print(f"{name:>11} = {P:11.4e} Pa")""" % RESULTS_SUBDIR)

# ---------------------------------------------------------------- S1 theory
md(r"""## 1. Which transport regime? The Knudsen number

Everything below is controlled by the **Knudsen number** $\mathrm{Kn}=\lambda/d$,
the ratio of the gas mean free path $\lambda$ to the particle diameter $d$:

$$
\lambda(P,T) = \frac{k_B T}{\sqrt{2}\,\pi\,d_\text{N2}^2\,P},
\qquad
\mathrm{Kn} = \frac{\lambda}{d}.
$$

- $\mathrm{Kn}\lesssim 0.1$ — **continuum**: the gas behaves as a fluid; heat
  conduction follows Fourier's law (very effective).
- $0.1\lesssim\mathrm{Kn}\lesssim 10$ — **transition**.
- $\mathrm{Kn}\gtrsim 10$ — **free molecular**: molecules fly ballistically
  between particle and wall; heat transfer is *linear in pressure* and weak.

With $d_\text{N2}\approx3.74\times10^{-10}$ m at 260 °C, $\lambda$ is ~90 µm at
**1 torr** but ~1.8 mm at **50 mtorr** and tens of metres at **2×10$^{-3}$ mtorr**.
So a typical 50–200 µm particle is in the *transition* regime at 1 torr and
*free molecular* everywhere below — i.e. the gas is thin enough that it conducts
heat only weakly.""")

code(r"""# Knudsen map across the three pressures, for the relevant particle sizes
diam = np.array([10, 25, 50, 75, 100, 150, 200, 300])
print(f"{'pressure':>11} | {'lambda':>10} | " + " ".join(f"{d:>6}um" for d in diam))
print("-"*78)
for name, P, _ in P_CASES:
    lam = cg.mean_free_path(P, T_G) * 1e6
    Kn = cg.knudsen_number(diam, P, T_G)
    print(f"{name:>11} | {lam:8.1f}um | " + " ".join(f"{k:8.2f}" for k in Kn))

# Regime map: diameter vs pressure, coloured by Kn
P_grid = np.logspace(np.log10(1e-4), np.log10(150), 200)   # Pa
d_grid = np.logspace(np.log10(5), np.log10(400), 200)       # um
PP, DD = np.meshgrid(P_grid, d_grid)
KN = cg.knudsen_number(DD, PP, T_G)

fig, ax = plt.subplots(figsize=(8.5, 5.5))
cf = ax.pcolormesh(PP, DD, KN, norm=LogNorm(vmin=1e-2, vmax=1e3), cmap="Spectral_r", shading="auto")
cs = ax.contour(PP, DD, KN, levels=[0.1, 10], colors="k", linewidths=1.5)
ax.clabel(cs, fmt={0.1: "Kn=0.1 (continuum edge)", 10: "Kn=10 (free-molecular edge)"}, fontsize=9)
for name, P, c in P_CASES:
    ax.axvline(P, color=c, ls="--", lw=2, label=name)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set(xlabel="System pressure (Pa)", ylabel="Particle diameter (µm)",
       title="Transport-regime map: Knudsen number Kn = λ/d (N₂, 260 °C)")
ax.legend(title="Operating P", loc="lower left")
fig.colorbar(cf, ax=ax, label="Kn (log scale)")
save(fig, "fai_cg_knudsen_map.png")
plt.show()""")

md(r"""**Reading the map.** The two black lines bracket the transition regime. The
three dashed verticals are the operating pressures. A 200 µm particle at 1 torr
sits just inside the transition band (Kn ≈ 0.44); drop to 50 mtorr and it is
already free-molecular (Kn ≈ 9); at 2×10$^{-3}$ mtorr it is *deep* free molecular
(Kn ≈ 2×10$^5$) — indistinguishable from vacuum. **Only the high-pressure /
large-particle top-left corner is continuum**, and none of the operating points
reach it.""")

# ---------------------------------------------------------------- S2 theory
md(r"""## 2. The two heat-input channels — radiation vs gas conduction

In the vacuum notebook the only heat source was wall radiation. With a carrier
gas there is a second channel: **gas-phase heat conduction** from the 260 °C N$_2$
to the (colder) particle. Its coefficient $h_\text{gas}$ has two limits that we
join as series resistances:

$$
h_\text{cont} = \frac{2\,k_\text{gas}}{d}\;(\text{Nu}=2,\ \text{continuum}),
\qquad
h_\text{fm} = \alpha_T\,\frac{\gamma+1}{\gamma-1}\,P\,\sqrt{\frac{R_s}{8\pi T_g}}\;(\text{free molecular}),
$$
$$
\frac{1}{h_\text{gas}} = \frac{1}{h_\text{cont}} + \frac{1}{h_\text{fm}}.
$$

Two features matter:
1. $h_\text{fm}\propto P$ — **free-molecular conduction vanishes as pressure
   drops**. This is why 50 mtorr and below are nearly vacuum.
2. $h_\text{cont}=2k_\text{gas}/d$ is **pressure-independent** but only reached at
   $\mathrm{Kn}\ll0.1$; it is the *ceiling* on gas conduction, set by the gas
   conductivity and the particle size.

Now compare to the **evaporative heat load** $q_\text{evap}=J_m\,\Delta H/M$. At
the full source temperature this is enormous, so the heat channels are hopelessly
outmatched until the particle cools enough for $q_\text{evap}$ to fall to meet
them.""")

code(r"""# Heat-flux balance at T_p = T_w (the instant the particle enters), 200 um
d0 = 200.0
q_rad_max = cg.SIGMA_SB * 0.5 * T_W**4                       # eps=0.5, T_p->0 ceiling
q_evap_Tw = kin.hertz_knudsen_mass_flux(T_W, kin.vapor_pressure_Pa(T_W,130.,215.)) * 130e3 / kin.M_FAI

print(f"At T_p = T_w = 260 C, 200 um particle:")
print(f"  q_evap (latent-heat load)      = {q_evap_Tw:12.3e} W/m^2")
print(f"  q_rad,max (eps=0.5)            = {q_rad_max:12.3e} W/m^2   (ratio {q_evap_Tw/q_rad_max:.0f}x)")
for name, P, _ in P_CASES:
    h = cg.gas_heat_transfer_coeff(d0, P, T_G)
    q_gas = h * (T_G - 0.0)   # absolute ceiling (T_p -> 0)
    print(f"  q_gas,max @ {name:>10} = {q_gas:12.3e} W/m^2   "
          f"(h_gas = {h:8.2f} W/m^2/K, ratio {q_evap_Tw/q_gas:.0f}x)")

# h_gas vs pressure, showing the continuum ceiling and the FM linear roll-off
P_sweep = np.logspace(-4, 5, 300)
fig, ax = plt.subplots(figsize=(8, 5))
for d in [50, 100, 200]:
    h = cg.gas_heat_transfer_coeff(d, P_sweep, T_G)
    ax.loglog(P_sweep, h, lw=2, label=f"d = {d} µm")
    ax.axhline(cg.h_continuum(d, T_G), ls=":", lw=1, color="gray")
for name, P, c in P_CASES:
    ax.axvline(P, color=c, ls="--", lw=1.5, label=name)
ax.set(xlabel="System pressure (Pa)", ylabel="Gas heat-transfer coeff. $h_\\mathrm{gas}$ (W/m²/K)",
       title="Gas conduction: linear in P (free molecular) up to the continuum ceiling 2k/d")
ax.legend(fontsize=8, ncols=2); ax.grid(alpha=0.3, which="both")
save(fig, "fai_cg_h_gas_vs_pressure.png")
plt.show()""")

md(r"""**Take-away.** At the moment a particle enters at 260 °C, evaporation pulls
heat ~2600× faster than radiation and — even at 1 torr — **hundreds of times
faster than gas conduction can supply**. The dotted grey lines are the continuum
ceilings $2k_\text{gas}/d$: note all three operating pressures sit on the sloped
(free-molecular, $\propto P$) part of the curve, well below the ceiling. The
particle therefore *must* cool until $q_\text{evap}(T_p)$ drops to meet
$q_\text{rad}+q_\text{gas}$.""")

# ---------------------------------------------------------------- S3 theory
md(r"""## 3. Coupled trajectory with the carrier gas

Same energy / mass ODE as the vacuum notebook, with the gas-conduction term added
and the evaporation flux $J$ now allowed to switch from free-molecular to
diffusion-limited as pressure rises (Section 5):

$$
m C_p\frac{dT_p}{dt} = A\big[\underbrace{\sigma\varepsilon(T_w^4-T_p^4)}_{\text{radiation}}
+ \underbrace{h_\text{gas}(T_g-T_p)}_{\text{gas conduction}}
- \underbrace{J(T_p,P)\tfrac{\Delta H}{M}}_{\text{evaporation}}\big],
\qquad
\frac{dr}{dt} = -\frac{J(T_p,P)}{\rho}.
$$

Gas and walls are both held at the 260 °C source temperature, and the particle
*starts* at the gas temperature (optimistic: it has already been pre-heated by
the gas before entering the zone). Solved by `cg.simulate_particle_gas`.""")

code(r"""diam_traj = [50, 100, 200]
fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), sharey=False)
for ax, d in zip(axes, diam_traj):
    for name, P, c in P_CASES:
        t, T_p, r, mf, t95 = cg.simulate_particle_gas(d, T_W, P, T_g_K=T_G, eps=0.5)
        ax.plot(t, T_p - 273.15, lw=2, color=c, label=f"{name}: t₉₅={t95:.1f}s")
    # vacuum reference (1st-extension model, cold-ish) and Tomas isothermal
    tv, Tv, rv, mfv, t95v = ext.simulate_particle(d, T_W, alpha=1.0, eps=0.5, T_initial_K=T_W)
    ax.plot(tv, Tv - 273.15, lw=1.5, ls=":", color="k", label=f"vacuum: t₉₅={t95v:.1f}s")
    ax.axhline(T_W - 273.15, color="gray", ls="--", lw=1, alpha=0.7)
    ax.set(xlabel="Time (s)", ylabel="Particle T (°C)", title=f"d = {d} µm",
           ylim=(120, 265))
    ax.legend(fontsize=7.5); ax.grid(alpha=0.3)
fig.suptitle("Section 3 — Particle temperature with N₂ carrier gas (gas & walls at 260 °C)",
             fontsize=13, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.95])
save(fig, "fai_cg_trajectories.png")
plt.show()""")

code(r"""# Summary table: steady-state T_p and t_95 vs pressure and size
print(f"{'d (um)':>7} | {'pressure':>11} | {'T_p,ss (C)':>10} | {'t_95':>12}")
print("-"*52)
for d in [50, 100, 200]:
    for name, P, _ in P_CASES:
        Tss = cg.steady_state_T_gas(d, T_W, P, T_g_K=T_G, eps=0.5) - 273.15
        _, _, _, _, t95 = cg.simulate_particle_gas(d, T_W, P, T_g_K=T_G, eps=0.5)
        t95_str = f"{t95*1000:8.0f} ms" if t95 < 1 else f"{t95:8.2f} s "
        print(f"{d:>7} | {name:>11} | {Tss:>10.1f} | {t95_str:>12}")
    Tss_v = ext.steady_state_T_radiative(T_W, eps=0.5) - 273.15
    print(f"{d:>7} | {'vacuum':>11} | {Tss_v:>10.1f} | {'(ref ~88 s)':>12}")
    print("-"*52)""")

md(r"""**Reading the trajectories.** The N$_2$ gas lifts the steady-state particle
temperature, but only modestly and only at 1 torr (red): ~168 °C versus ~141 °C
in vacuum (black dotted). At 50 mtorr (orange) and 2×10$^{-3}$ mtorr (blue) the
curves collapse onto the vacuum case — the gas is too thin to matter. Crucially,
**at no operating pressure does the particle approach the 260 °C source line**
(grey dashed). Smaller particles evaporate *faster* (lower $t_{95}$, because
$t_{95}\propto r$) but settle at essentially the *same* low temperature, because
the free-molecular $h_\text{fm}$ that dominates at 1 torr is **independent of
particle size**.""")

# ---------------------------------------------------------------- S4 theory
md(r"""## 4. How much pressure *would* it take? The crossover

If gas conduction is the lever, how high must the pressure go before the particle
is held near the source temperature? Sweep $P$ from deep vacuum to 1 atm and read
off the steady-state $T_p$.""")

code(r"""P_sweep = np.logspace(-4, np.log10(1.013e5), 250)   # Pa, vacuum -> 1 atm
fig, ax = plt.subplots(figsize=(8.5, 5.5))
for d in [25, 50, 100, 200]:
    Tss = np.array([cg.steady_state_T_gas(d, T_W, P, T_g_K=T_G, eps=0.5) for P in P_sweep]) - 273.15
    ax.semilogx(P_sweep, Tss, lw=2, label=f"d = {d} µm")
ax.axhline(T_W - 273.15, color="k", ls="--", lw=1.5, alpha=0.7, label="T_source = 260 °C (isothermal)")
for name, P, c in P_CASES:
    ax.axvline(P, color=c, ls=":", lw=1.5)
    ax.text(P, 132, name, rotation=90, va="bottom", ha="right", color=c, fontsize=8)
ax.axvspan(P_CASES[2][1], P_CASES[0][1], color="gray", alpha=0.08)
ax.text(np.sqrt(P_CASES[2][1]*P_CASES[0][1]), 250, "operating\nrange", ha="center",
        color="gray", fontsize=9)
ax.set(xlabel="System pressure (Pa)", ylabel="Steady-state particle T (°C)",
       title="Steady-state T_p vs pressure — where does the gas restore isothermal?",
       ylim=(130, 265))
ax.legend(fontsize=9, loc="center left"); ax.grid(alpha=0.3, which="both")
save(fig, "fai_cg_steady_state_vs_pressure.png")
plt.show()

print("Steady-state T_p (C) for a 200 um particle:")
for P_torr in [0.05, 1, 10, 50, 100, 760]:
    Tss = cg.steady_state_T_gas(200, T_W, P_torr*cg.TORR_TO_PA, T_g_K=T_G, eps=0.5) - 273.15
    print(f"  {P_torr:7.2f} torr  ->  T_p,ss = {Tss:6.1f} C   (gap {260-Tss:5.1f} C)")""")

md(r"""**Take-away — the central design message.** Gas conduction does not pull
$T_p$ within ~15 °C of the source even at **1 atm**, and the operating range
(shaded) lives on the steep lower part of the curve where every order of
magnitude in pressure buys only ~25 °C.

**Note the curves for different diameters essentially overlap** — steady-state
$T_p$ is almost *size-independent*. This is not an accident: a smaller particle
conducts heat better ($h_\text{cont}\propto1/d$) **but also evaporates faster** in
the diffusion-limited regime ($J_\text{diff}\propto1/d$, Section 5), so the extra
heat-in and the extra heat-out very nearly cancel. **Particle size is therefore
*not* a lever on the steady-state temperature** (though it still sets the
evaporation *time*, since $t_{95}\propto r$).

So only two things actually restore near-isothermal operation:

1. **Much higher pressure** (push deep into the continuum, ≫ 1 torr) — but even
   1 atm leaves a ~15 °C gap for these particles, and raising chamber pressure
   that far is usually impractical for a sublimation source.
2. **Conductive contact** (effusion cell, heated tray, packed/heated tube) bypasses
   the gas entirely and is ~10$^5$× more effective per unit area — this is the
   configuration in which the original isothermal 20 ms analysis is valid.""")

# ---------------------------------------------------------------- S5 theory
md(r"""## 5. Does the gas slow evaporation too? (Hertz–Knudsen vs diffusion)

A carrier gas also changes *how the vapour leaves*. At very low pressure the FAI
molecules fly away ballistically (Hertz–Knudsen, size-independent). As pressure
rises they must **diffuse** through the N$_2$, so the flux becomes Stefan/Maxwell
diffusion-limited:

$$
J_\text{HK}=\alpha P_\text{eq}\sqrt{\tfrac{M}{2\pi R T}},\qquad
J_\text{diff}=\frac{D\,M\,P_\text{eq}}{R\,T\,r},\qquad
\frac1J=\frac1{J_\text{HK}}+\frac1{J_\text{diff}},
$$

with $D$ the FAI-in-N$_2$ diffusivity (Chapman–Enskog, $D\propto T^{3/2}/P$).""")

code(r"""# Compare the evaporation flux models vs pressure at fixed T (260 C), 200 um
P_sweep = np.logspace(-4, 5, 300)
T_eval = T_W
P_eq = kin.vapor_pressure_Pa(T_eval, 130., 215.)
J_hk = 1.0 * P_eq * np.sqrt(kin.M_FAI/(2*np.pi*kin.R*T_eval))    # size independent
r0 = 200e-6/2
J_diff = cg.diffusion_coeff_FAI_in_N2(T_eval, P_sweep) * kin.M_FAI * P_eq / (kin.R*T_eval*r0)
J_eff = 1.0/(1.0/J_hk + 1.0/J_diff)

fig, ax = plt.subplots(figsize=(8, 5))
ax.loglog(P_sweep, np.full_like(P_sweep, J_hk), lw=2, ls="--", label="Hertz–Knudsen (free molecular)")
ax.loglog(P_sweep, J_diff, lw=2, ls=":", label="Diffusion-limited (continuum)")
ax.loglog(P_sweep, J_eff, lw=2.5, color="k", label="Effective (series)")
for name, P, c in P_CASES:
    ax.axvline(P, color=c, ls="--", lw=1.5, label=name)
ax.set(xlabel="System pressure (Pa)", ylabel="Surface mass flux J (kg/m²/s)",
       title="Evaporation flux at 260 °C, 200 µm — gas only throttles it above ~1 torr",
       ylim=(1e-1, 1e3))
ax.legend(fontsize=8, ncols=2); ax.grid(alpha=0.3, which="both")
save(fig, "fai_cg_evap_flux_models.png")
plt.show()

for name, P, _ in P_CASES:
    Jd = cg.diffusion_coeff_FAI_in_N2(T_eval, P)*kin.M_FAI*P_eq/(kin.R*T_eval*r0)
    Je = 1.0/(1.0/J_hk + 1.0/Jd)
    print(f"  {name:>11}: J_HK={J_hk:6.2f}  J_diff={Jd:9.2e}  J_eff={Je:6.2f} kg/m²/s "
          f"({100*Je/J_hk:4.0f}% of HK)")""")

md(r"""**Take-away.** Diffusion only throttles evaporation once $J_\text{diff}$
(which falls as $1/P$) drops below the Hertz–Knudsen flux — that happens *above*
~1 torr. At all three operating pressures the effective flux is within a few
percent of the free-molecular Hertz–Knudsen value, so the gas does **not**
meaningfully slow evaporation here. (And note this is evaluated at 260 °C; once
the particle has cooled, $P_\text{eq}$ collapses and the vapour is even more
dilute, pushing further into the free-molecular limit.) The whole story is the
**heat** balance of Sections 3–4, not the mass transport.""")

# ---------------------------------------------------------------- S6 channel
md(r"""## 6. The real flow channel — does anything sublime before it exits?

The carrier gas does not sit still: it flows through the distribution manifold
that feeds the deposition zone. From the CFD pressure field, that manifold is a
**centre-fed comb** — the crucible enters at the bottom-centre and the flow fans
out into finger channels — with **rectangular cross-section 6 mm × 13 mm**,
**length ~100 mm** per run, and an **absolute pressure of ~0.36–0.81 torr**
(highest at the hot central inlet, falling toward the finger tips). Every point is
**below 1 torr**, so the whole channel lives in the transition / free-molecular
regime of Sections 3–4 — the regime where the gas barely warms the particle.

**Two Knudsen numbers coexist** and must not be confused:

| Length scale | Kn at ~0.5 torr, 260 °C | Flow model |
|---|---|---|
| Channel hydraulic dia. $D_h\approx8.2$ mm | $\mathrm{Kn}\approx0.02$ | **continuum** (laminar duct flow) |
| A 50 µm **particle** | $\mathrm{Kn}\approx3.5$ | **free molecular** (heat transfer, §2–3) |

So the *gas* flows as a continuum (slip) fluid through the millimetre channel,
while heat transfer to a *micron* particle inside that same flow is free
molecular. We model the duct flow as isothermal laminar compressible flow
($d(p^2)/dx=\text{const}$) to get the **gas residence time**, then compare it to
the particle evaporation times computed above.

The schematic below recreates that centre-fed comb manifold — colour is absolute
pressure, with the geometry and the 0.36–0.81 torr range matched to the CFD
contour (highest at the central crucible inlet, falling toward the finger tips).""")

code(r"""# --- Schematic of the centre-fed comb manifold, coloured by absolute pressure ---
# Geometry + pressure range (0.355-0.81 torr) matched to the CFD contour.
# (Illustrative: pressure is drawn proportional to path distance from the inlet.)
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize

P_IN_TORR, P_OUT_TORR = 0.81, 0.355

def _half_path(sign):
    pts = [(0.0, 0.0)]
    for i in range(8):                       # 8 castellated "teeth" = comb fingers
        pts += [(i+0.25, 0.0), (i+0.25, -2.0), (i+0.75, -2.0), (i+0.75, 0.0), (i+1.0, 0.0)]
    arr = np.array([(sign*x, y) for x, y in pts], float)
    dense = np.vstack([a + np.linspace(0, 1, 12)[:, None]*(b - a)
                       for a, b in zip(arr[:-1], arr[1:])])
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))])
    return dense, s

fig, ax = plt.subplots(figsize=(13, 4.2))
norm = Normalize(P_OUT_TORR, P_IN_TORR)
cmap = plt.cm.rainbow
for sign in (+1, -1):
    pts, s = _half_path(sign)
    p = P_IN_TORR - (P_IN_TORR - P_OUT_TORR) * s / s.max()
    segs = np.stack([pts[:-1], pts[1:]], axis=1)
    lc = LineCollection(segs, cmap=cmap, norm=norm, linewidths=7, capstyle="round")
    lc.set_array(0.5*(p[:-1] + p[1:]))
    ax.add_collection(lc)
# central feed stem + crucible inlet (highest pressure)
ax.plot([0, 0], [0, -1.1], color=cmap(norm(P_IN_TORR)), lw=9, solid_capstyle="round", zorder=1)
ax.add_patch(Circle((0, -1.6), 0.5, fill=False, ec=cmap(norm(P_IN_TORR)), lw=2.5))
ax.text(0, -1.62, "crucible\ninlet", ha="center", va="center", fontsize=7)
ax.set_xlim(-9.5, 9.5); ax.set_ylim(-3.0, 1.0); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("Schematic of the centre-fed comb manifold — colour = absolute pressure\n"
             "(geometry & 0.36–0.81 torr range matched to the CFD contour; 6×13 mm channels, ~100 mm runs)",
             fontsize=11)
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=0.8, pad=0.02)
cb.set_label("Absolute pressure (torr)")
save(fig, "fai_cg_manifold_schematic.png")
plt.show()""")

code(r"""# Channel: 6 x 13 mm rectangle, 100 mm long, N2 at 260 C.
# Pressure drop from the CFD contour (0.81 -> 0.355 torr); text range as a bracket.
A_CH, B_CH, L_CH = 6e-3, 13e-3, 0.100
cases = [("CFD contour", 0.81, 0.355), ("text range", 1.30, 0.60)]
for tag, p1, p2 in cases:
    ch = cg.channel_flow(p1*cg.TORR_TO_PA, p2*cg.TORR_TO_PA, L_CH, A_CH, B_CH, T_G)
    print(f"{tag} ({p1}->{p2} torr): D_h={ch['D_h_mm']:.2f} mm  Re={ch['Re']:.1f} (laminar)  "
          f"u={ch['u_in']:.0f}->{ch['u_out']:.0f} m/s  Ma_out={ch['mach_out']:.2f}")
    print(f"    gas residence time t_res = {ch['t_res_s']*1e3:.2f} ms   (flow {ch['sccm']:.2f} sccm)")

# Pressure & velocity along the 100 mm channel (CFD case)
p1, p2 = 0.81*cg.TORR_TO_PA, 0.355*cg.TORR_TO_PA
ch = cg.channel_flow(p1, p2, L_CH, A_CH, B_CH, T_G)
xx = np.linspace(0, L_CH, 200)
p_x = np.sqrt(p1**2 - (p1**2 - p2**2)*xx/L_CH)
u_x = ch["G"]*cg.R_S_N2*T_G/p_x

fig, (axp, axc) = plt.subplots(1, 2, figsize=(14, 4.8))
ax2 = axp.twinx()
axp.plot(xx*1e3, p_x/cg.TORR_TO_PA, color="tab:red", lw=2.2, label="pressure")
ax2.plot(xx*1e3, u_x, color="tab:blue", lw=2.2, ls="--", label="velocity")
axp.set(xlabel="Distance along channel (mm)", ylabel="Absolute pressure (torr)",
        title=f"Channel flow (6×13 mm, 100 mm): gas crosses in {ch['t_res_s']*1e3:.1f} ms")
axp.yaxis.label.set_color("tab:red"); ax2.set_ylabel("Gas velocity (m/s)", color="tab:blue")
axp.tick_params(axis="y", colors="tab:red"); ax2.tick_params(axis="y", colors="tab:blue")
axp.grid(alpha=0.3)

# Compare particle evaporation time to the channel dwell, across sizes
d_um = np.array([5, 10, 25, 50, 100, 200])
t_iso = np.array([kin.time_to_evaporate(d, T_W, 130., 215.) for d in d_um])       # 260 C, conductive
t_gas = np.array([cg.simulate_particle_gas(d, T_W, 0.5*cg.TORR_TO_PA, eps=0.5)[4] for d in d_um])  # cool
axc.semilogy(d_um, t_iso*1e3, "o-", color="tab:green", lw=2, label="isothermal 260 °C (conductive contact)")
axc.semilogy(d_um, t_gas*1e3, "s-", color="tab:orange", lw=2, label="gas-cooled ~0.5 torr (~150 °C)")
t_lo, t_hi = 1.42, 2.19   # channel dwell bracket (ms), from the two pressure cases
axc.axhspan(t_lo, t_hi, color="tab:blue", alpha=0.18)
axc.text(8, t_hi*1.3, "channel dwell ≈ 1.4–2.2 ms", color="tab:blue", fontsize=9)
axc.set(xlabel="Particle diameter (µm)", ylabel="Evaporation time $t_{95}$ (ms)",
        title="Can the particle sublime within the channel dwell?")
axc.grid(alpha=0.3, which="both"); axc.legend(fontsize=8.5, loc="lower right")
fig.suptitle("Section 6 — Real-channel residence time vs particle evaporation time",
             fontsize=13, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.95])
save(fig, "fai_cg_channel_residence.png")
plt.show()""")

md(r"""**The decisive, hardware-grounded result.** The gas crosses the 100 mm
channel in only **~1.4–2.2 ms** (deeply laminar, $\mathrm{Re}\sim7$–18, subsonic).
An entrained particle has the same ~2 ms to sublime. Compare that to the
evaporation times:

- **In the actual cool, gas-coupled regime** (~150 °C, orange) even a 5 µm
  particle needs ~380 ms — **~200× longer than the dwell**. Nothing in a
  realistic powder sublimes appreciably before it exits the channel; particles
  pass through cold and partly-evaporated, then deposit on the finger walls /
  downstream filters (Tomas's *"build up on filters?"*).
- **Only if the particle were held at the full 260 °C** (green — i.e. in
  *conductive contact*, not free-flying) do the small sizes finish in time: a
  5 µm particle sublimes in ~0.5 ms and a ~10–25 µm particle in ~1–2.5 ms, right
  at the channel dwell.

So the channel geometry sharpens the same conclusion: **at these sub-torr
pressures the carrier gas cannot deliver the heat fast enough, and the residence
time is far too short for a free-flying particle to sublime. The two viable
routes are (i) put the powder in conductive contact with the 260 °C surface, or
(ii) use very fine (≲ 10–20 µm) powder *and* hold it hot — not rely on the gas.**""")

# ---------------------------------------------------------------- S6 implications
md(r"""## 7. Implications for the source design

1. **The carrier gas at 1 torr–2×10$^{-3}$ mtorr does not restore isothermal
   operation for free-flying particles.** It warms a 200 µm particle from ~141 °C
   to at most ~168 °C (at 1 torr) and shortens the evaporation time from ~88 s to
   ~11 s — a real improvement, but still ~500× slower than the isothermal 20 ms
   and far from complete in any realistic chamber dwell.
2. **Pressure is a weak lever in this regime.** Because 1 torr already sits in the
   transition band, going from 50 mtorr to 1 torr (a 20× pressure increase) only
   raises $T_p$ by ~23 °C. Sub-torr pressure changes barely move the result.
3. **If the goal is fast, complete sublimation, change the coupling, not the
   pressure.** The most effective fix is to keep the powder in **conductive
   contact** with the 260 °C surface (effusion / tray / packed-tube source) — then
   the isothermal 20 ms analysis and the companion particle-size lever apply.
   Raising chamber pressure toward the continuum helps only weakly (Section 4) and
   — because smaller particles evaporate faster in the diffusion regime exactly as
   fast as they conduct heat better — **particle size does not buy a hotter
   particle**, only a faster (but still cool) one.
4. **If the gas-coupled, low-pressure, free-flying configuration is fixed by other
   constraints**, then the design target is *residence time*, not temperature:
   the particle evaporates slowly at ~150–170 °C, so the chamber must provide
   seconds (not milliseconds) of dwell, or the feed must be small enough that even
   the slow flux finishes in the available time.
5. **The one upside of the cool particle:** at ~150–170 °C the *gas-phase
   decomposition* rate (Arrhenius, $E_a\approx250$ kJ/mol) is orders of magnitude
   lower than at 260 °C, so whatever does sublime makes very little HCN. The
   trade is sublimation completeness against decomposition — exactly the tension
   the companion notebooks quantify.""")

code(r"""# Quantify point 5: decomposition rate at the cool steady-state vs at the source T
for name, P, _ in P_CASES:
    Tss = cg.steady_state_T_gas(200, T_W, P, T_g_K=T_G, eps=0.5)
    k_ratio = kin.arrhenius(Tss, kin.EA_DECOMP_DRY_KJ) / kin.arrhenius(T_W, kin.EA_DECOMP_DRY_KJ)
    print(f"  {name:>11}: T_p,ss = {Tss-273.15:5.1f} C  ->  k_decomp / k_decomp(260C) = {k_ratio:.2e}")
print("\n(Cooler particle = exponentially less gas-phase HCN per unit vapour — but it")
print(" also barely sublimes. Completeness vs decomposition is the real trade-off.)")""")

# ---------------------------------------------------------------- refs
md(r"""## 8. Code & references

New physics for this notebook lives in
[codes/fai_kinetics_carrier_gas.py](../codes/fai_kinetics_carrier_gas.py)
(`python codes/fai_kinetics_carrier_gas.py` runs a self-test). It imports — and
leaves untouched — `fai_decomposition_kinetics.py` (Tomas's baseline) and
`fai_kinetics_extended.py` (the vacuum energy balance).

| Function | Returns |
|---|---|
| `mean_free_path(P, T)` / `knudsen_number(d, P, T)` | N₂ mean free path; Kn = λ/d |
| `gas_heat_transfer_coeff(d, P, T_g)` | $h_\text{gas}$ (continuum ⟷ free-molecular series) |
| `evaporation_flux(T_p, P, d, …)` | surface flux (Hertz–Knudsen ⟷ diffusion series) |
| `simulate_particle_gas(d, T_w, P, …)` | coupled $T_p(t), r(t)$, returns $t_{95}$ |
| `steady_state_T_gas(d, T_w, P, …)` | steady-state particle T where heat in = latent load |
| `channel_flow(p_in, p_out, L, a, b, T)` | rectangular-duct flow: $D_h$, Re, velocity, **gas residence time** |

### References (in addition to the companion notebooks' lists)

1. Kennard, E. H. **Kinetic Theory of Gases** (McGraw-Hill, 1938), ch. 8 — the
   free-molecular heat-conduction coefficient used for $h_\text{fm}$.
2. Springer, G. S. **Heat Transfer in Rarefied Gases.** *Adv. Heat Transfer*
   **1971**, *7*, 163 — continuum⟷free-molecular interpolation for a sphere.
3. Filippov, A. V.; Rosner, D. E. **Energy transfer between a nanoparticle and gas
   at high temperature.** *Int. J. Heat Mass Transfer* **2000**, *43*, 127.
4. Poling, B. E.; Prausnitz, J. M.; O'Connell, J. P. **The Properties of Gases and
   Liquids**, 5th ed. (McGraw-Hill, 2001), ch. 11 — Chapman–Enskog binary
   diffusion ($D$ of FAI in N₂).
5. Shah, R. K.; London, A. L. **Laminar Flow Forced Convection in Ducts**
   (Academic Press, 1978) — the $f\!\cdot\!\mathrm{Re}$ correlation for
   rectangular ducts used in the channel residence-time calculation (Section 6).
6. Companion: [FAI_kinetics_extended_analysis.ipynb](FAI_kinetics_extended_analysis.ipynb)
   (vacuum energy balance) and
   [FAI_time_dependence_decomposition_kinetics.ipynb](FAI_time_dependence_decomposition_kinetics.ipynb)
   (Tomas's isothermal baseline).""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "base", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}
out_path = "../notebooks/FAI_kinetics_extended_analysis_further_carrier_gas.ipynb"
with open(out_path, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print(f"wrote {out_path} with {len(cells)} cells")
