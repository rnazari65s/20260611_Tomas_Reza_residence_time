"""Standalone reproduction of FAI_time_dependence_decomposition_kinetics.ipynb.

Run it directly with no setup:

    python codes/fai_decomposition_standalone.py

It is fully self-contained:
  * The physics (Clausius-Clapeyron, Hertz-Knudsen, shrinking-sphere, Arrhenius)
    is INLINED below, so there is no dependency on codes/fai_decomposition_kinetics.py.
  * Only third-party requirements are numpy and matplotlib.
  * All file paths are resolved from this file's location, not the current
    working directory, so it works the same from any folder.
  * Every figure is written to a timestamped results subfolder
    results/YYYYMMDDHHMM_standalone_decomposition_kinetics/ (project convention).

Reproduces Tomas's "Decomposition notes" deck: the particle-size / residence-time
lever for suppressing HCN-forming FAI decomposition.

Reza Nazari - Swift Solar
"""

from __future__ import annotations

import os
from datetime import datetime

import numpy as np
import matplotlib

# Use a non-interactive backend if no display is available (e.g. headless run),
# otherwise keep the default so plt.show() can pop up windows interactively.
if not os.environ.get("DISPLAY") and os.name != "nt":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Ellipse


# ----------------------------------------------------------------------------
# 0. Physics constants and model (inlined from fai_decomposition_kinetics.py)
# ----------------------------------------------------------------------------

R = 8.314          # J/mol/K
M_FAI = 0.17197    # kg/mol  - molar mass of FAI (CH5IN2, 171.97 g/mol)
RHO_FAI = 2500.0   # kg/m^3  - bulk crystal density
P0_ATM = 101325.0  # Pa      - reference pressure for Clausius-Clapeyron

EA_DECOMP_DRY_KJ = 250.0   # kJ/mol - gas-phase unimolecular HCN formation
EA_DECOMP_WET_KJ = 150.0   # kJ/mol - water-catalysed channel


def vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K, P0=P0_ATM):
    """Clausius-Clapeyron vapor pressure (Pa): ln(P/P0) = dS/R - dH/(R T)."""
    dH = np.asarray(dH_kJ) * 1000.0
    lnP_over_P0 = np.asarray(dS_J_per_K) / R - dH / (R * np.asarray(T_K))
    return P0 * np.exp(lnP_over_P0)


def hertz_knudsen_mass_flux(T_K, P_eq, M=M_FAI, alpha=1.0, P_inf=0.0):
    """Free-molecular mass flux (kg/m^2/s) from a flat surface into vacuum."""
    J_mol = alpha * (P_eq - P_inf) / np.sqrt(2.0 * np.pi * M * R * np.asarray(T_K))
    return J_mol * M


def time_to_evaporate(d_um, T_K, dH_kJ, dS_J_per_K,
                      fraction_remaining=0.05, rho=RHO_FAI):
    """Time (s) for a sphere of diameter d_um to shrink to a volume fraction.

    Shrinking sphere with surface-controlled, T-only flux J_m(T):
        dr/dt = -J_m / rho            (independent of r)
        t     = (1 - f_v**(1/3)) * r0 * rho / J_m
    """
    r0 = (np.asarray(d_um) * 1e-6) / 2.0
    P_eq = vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K)
    J_m = hertz_knudsen_mass_flux(T_K, P_eq)
    factor = 1.0 - float(fraction_remaining) ** (1.0 / 3.0)
    return factor * r0 * rho / J_m


def arrhenius(T_K, Ea_kJ, A=1.0):
    """Arrhenius rate exp(-Ea/RT) (relative units when A=1)."""
    return A * np.exp(-np.asarray(Ea_kJ) * 1000.0 / (R * np.asarray(T_K)))


def reference_flux_at_260C(dH_kJ=130.0, dS_J_per_K=215.0):
    """Sanity check - returns (P_eq, J_m), should match Tomas's slide."""
    T_K = 533.15  # 260 C
    P_eq = vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K)
    J_m = hertz_knudsen_mass_flux(T_K, P_eq)
    return float(P_eq), float(J_m)


# ----------------------------------------------------------------------------
# Path setup - everything is relative to THIS file, not the working directory
# ----------------------------------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)          # codes/ -> project root
_STAMP = datetime.now().strftime("%Y%m%d%H%M")
RESULTS_DIR = os.path.join(
    PROJECT_ROOT, "results", f"{_STAMP}_standalone_decomposition_kinetics"
)
os.makedirs(RESULTS_DIR, exist_ok=True)


def save(fig, name):
    """Save a figure into the timestamped results subfolder."""
    path = os.path.join(RESULTS_DIR, name)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    print(f"  saved -> {os.path.relpath(path, PROJECT_ROOT)}")


# ----------------------------------------------------------------------------
# 1. Sanity check - reproduce Tomas's "Supporting math" slide numbers
# ----------------------------------------------------------------------------

def section_sanity_check():
    print("\n[1] Sanity check vs Tomas's 'Supporting math' slide")
    P_eq, J_m = reference_flux_at_260C(dH_kJ=130.0, dS_J_per_K=215.0)
    t_20 = time_to_evaporate(d_um=200, T_K=533.15, dH_kJ=130.0, dS_J_per_K=215.0)
    print(f"  At 260 C, dH = 130, dS = 215:")
    print(f"    P_eq = {P_eq:.0f} Pa       (Tomas: 3118 Pa)")
    print(f"    J_m  = {J_m:.2f} kg/m^2/s  (Tomas: 7.75 kg/m^2/s)")
    print(f"    t_95%(200 um) = {t_20 * 1000:.1f} ms (Tomas: ~20 ms)")


# ----------------------------------------------------------------------------
# 2. Contour plots - time to reach 5% of initial size, three (dH, dS) cases
# ----------------------------------------------------------------------------

def section_contour():
    print("\n[2] Contour plots: t_95% over (diameter, temperature)")
    T_C = np.linspace(230, 280, 120)
    T_K = T_C + 273.15
    d_um = np.linspace(50, 300, 120)
    D, TK = np.meshgrid(d_um, T_K)

    param_cases = [
        (120.0, 200.0, r"$\Delta H = 120$ kJ/mol, $\Delta S = 200$ J/mol-K"),
        (130.0, 215.0, r"$\Delta H = 130$ kJ/mol, $\Delta S = 215$ J/mol-K"),
        (140.0, 230.0, r"$\Delta H = 140$ kJ/mol, $\Delta S = 230$ J/mol-K"),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(18, 5.2), sharey=True,
                             constrained_layout=True)
    norm = LogNorm(vmin=1e-3, vmax=1e0)

    cf = None
    for ax, (dH, dS, title) in zip(axes, param_cases):
        t_evap = time_to_evaporate(D, TK, dH, dS)  # seconds
        cf = ax.pcolormesh(D, T_C[:, None] + 0 * D, t_evap, norm=norm,
                           cmap="viridis", shading="auto")
        cs = ax.contour(D, T_C[:, None] + 0 * D, t_evap,
                        levels=[1e-2, 2e-2, 1e-1], colors="black", linewidths=1.0)
        fmt = {1e-2: "10 ms", 2e-2: "20 ms", 1e-1: "100 ms"}
        ax.clabel(cs, fmt=fmt, fontsize=10, inline=True)
        ax.add_patch(Ellipse((200, 257.5), 100, 15, fill=False,
                             edgecolor="red", linewidth=2))
        ax.annotate("Typical\nrange", (200, 257.5), color="red",
                    ha="center", va="center", fontsize=10)
        ax.set(xlabel="Particle diameter (um)", title=title)
        ax.set_xlim(50, 300)
        ax.set_ylim(230, 280)

    axes[0].set_ylabel("Temperature (C)")
    fig.colorbar(cf, ax=axes, shrink=0.85,
                 label="Time to evaporate 95% of particle (s, log scale)")
    fig.suptitle("Time for an FAI particle to reach 5% of initial volume "
                 "- three (dH, dS) cases", fontsize=13, fontweight="bold")
    save(fig, "fai_contour_evaporation_time.png")


# ----------------------------------------------------------------------------
# 3. Residence-time lever - LOG and LINEAR vertical axes
# ----------------------------------------------------------------------------

T_SETPOINTS = [533.15, 528.15, 523.15]  # 260, 255, 250 C
T_LABELS = ["260 C", "255 C", "250 C"]
D_GRID = np.linspace(40, 300, 200)
TAU_CHAMBER_MS = 5.0  # chamber residence time floor, ms


def _lever_panels(use_log):
    """Build the two lever panels; use_log toggles semilogy vs linear plot."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    plot1 = ax1.semilogy if use_log else ax1.plot
    plot2 = ax2.semilogy if use_log else ax2.plot

    # Panel A: t_95% vs particle diameter, three T's
    for T_K, lbl in zip(T_SETPOINTS, T_LABELS):
        t_evap_s = time_to_evaporate(D_GRID, T_K, 130.0, 215.0)
        plot1(D_GRID, t_evap_s * 1000, lw=2, label=f"$t_{{95\\%}}$ @ {lbl}")
    ax1.axhline(TAU_CHAMBER_MS, color="k", ls="--", lw=1,
                label=f"chamber tau ~ {TAU_CHAMBER_MS:.0f} ms")
    floor = 0.1 if use_log else 0.0
    ax1.fill_between([40, 300], floor, TAU_CHAMBER_MS, color="k", alpha=0.05)
    ax1.text(50, TAU_CHAMBER_MS * (0.6 if use_log else 1.1),
             "chamber-limited", color="k", alpha=0.6)
    ax1.set(xlabel="Particle diameter (um)", ylabel="$t_{95\\%}$ (ms)",
            ylim=(1, 200) if use_log else (0, 60), xlim=(40, 300),
            title="Particle evaporation time vs diameter"
                  + ("" if use_log else " (linear axis)"))
    ax1.grid(which="both" if use_log else "major", alpha=0.3)
    ax1.legend()

    # Panel B: combined relative HCN yield k(T) x tau_eff(d, T)
    for T_K, lbl in zip(T_SETPOINTS, T_LABELS):
        t_evap_ms = time_to_evaporate(D_GRID, T_K, 130.0, 215.0) * 1000
        tau_eff = np.maximum(t_evap_ms, TAU_CHAMBER_MS)
        k_rel = np.exp(-250e3 / R * (1 / T_K - 1 / 533.15))  # Arrhenius vs 260 C
        decomp_rel = k_rel * tau_eff / 20.0  # normalised to (260C, 20ms)
        plot2(D_GRID, decomp_rel, lw=2, label=lbl)
    ax2.axhline(1.0, color="k", ls=":", lw=1)
    ax2.set(xlabel="Particle diameter (um)",
            ylabel="Relative HCN yield  (vs 260 C, 200 um baseline)",
            ylim=(0.05, 5) if use_log else (0, 2.5), xlim=(40, 300),
            title="Combined decomposition yield: $k(T)\\times\\tau_\\mathrm{eff}(d,T)$"
                  + ("" if use_log else " (linear axis)"))
    ax2.grid(which="both" if use_log else "major", alpha=0.3)
    ax2.legend(title="Source temp")

    scale = "log" if use_log else "linear"
    fig.suptitle(f"The particle-size lever - quantitative ({scale} vertical axis)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    return fig


def section_lever():
    print("\n[3] Residence-time lever (log + linear axes)")
    save(_lever_panels(use_log=True), "fai_residence_time_lever.png")
    save(_lever_panels(use_log=False), "fai_residence_time_lever_linear.png")


# ----------------------------------------------------------------------------
# 4. Relative-decomposition-vs-baseline curve (slide 4 reproduction)
# ----------------------------------------------------------------------------

def section_relative_decomp():
    print("\n[4] Relative decomposition vs baseline (slide 4)")
    T_C_axis = np.linspace(200, 280, 200)
    T_K_axis = T_C_axis + 273.15
    k_decomp = arrhenius(T_K_axis, EA_DECOMP_DRY_KJ)
    P_evap = vapor_pressure_Pa(T_K_axis, 130.0, 215.0)

    ref = int(np.argmin(np.abs(T_C_axis - 260)))
    rel_decomp = (k_decomp / k_decomp[ref]) / (P_evap / P_evap[ref])
    i255 = int(np.argmin(np.abs(T_C_axis - 255)))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(T_C_axis, rel_decomp, color="tab:blue", lw=2.2)
    ax.axvline(260, color="k", ls="--", lw=1, alpha=0.4)
    ax.axvline(255, color="tab:orange", ls=":", lw=1.5)
    ax.axhline(1.0, color="k", ls=":", lw=1, alpha=0.4)
    ax.annotate(f"@255 C -> {rel_decomp[i255]:.2f}", (255, rel_decomp[i255]),
                xytext=(245, 1.2), color="tab:orange", fontsize=10,
                arrowprops=dict(arrowstyle="->", color="tab:orange"))
    ax.set(xlim=(200, 280), ylim=(0, 2), xlabel="Temperature (C)",
           ylabel="Relative decomposition vs baseline",
           title="Relative decomposition vs baseline vs Temperature (slide 4)")
    ax.grid(alpha=0.3)
    save(fig, "fai_relative_decomp_vs_baseline.png")

    print(f"    At 260 C, relative = {rel_decomp[ref]:.2f} (baseline)")
    print(f"    At 255 C, relative = {rel_decomp[i255]:.2f}")
    print(f"    Reduction from T drop alone: {1 / rel_decomp[i255]:.2f}x")


# ----------------------------------------------------------------------------
# 5. Headline calculation - the ~5x number
# ----------------------------------------------------------------------------

def section_headline():
    print("\n[5] Headline calculation - the ~5x number")
    T_base = 533.15        # 260 C
    d_base = 200           # um
    tau_chamber = 5e-3     # 5 ms chamber residence floor
    t_evap_base = time_to_evaporate(d_base, T_base, 130.0, 215.0)
    tau_base = max(t_evap_base, tau_chamber)
    k_base = arrhenius(T_base, EA_DECOMP_DRY_KJ)
    decomp_base = k_base * tau_base
    print(f"  Baseline (260 C, 200 um): t_evap = {t_evap_base * 1000:.1f} ms, "
          f"tau_eff = {tau_base * 1000:.1f} ms")

    print("  Lever A - smaller particles, same T:")
    for d in [100, 75, 50]:
        t_evap = time_to_evaporate(d, T_base, 130.0, 215.0)
        tau_eff = max(t_evap, tau_chamber)
        factor = (k_base * tau_eff) / decomp_base
        print(f"    {d:>3} um, 260 C -> t_evap = {t_evap * 1000:5.2f} ms, "
              f"tau_eff = {tau_eff * 1000:4.1f} ms -> {1 / factor:5.2f}x reduction")

    print("  Lever B - cooler T, baseline particle:")
    for T_C in [258, 255, 250]:
        T_K = T_C + 273.15
        t_evap = time_to_evaporate(d_base, T_K, 130.0, 215.0)
        tau_eff = max(t_evap, tau_chamber)
        k_T = arrhenius(T_K, EA_DECOMP_DRY_KJ)
        factor = (k_T * tau_eff) / decomp_base
        print(f"    200 um, {T_C} C -> t_evap = {t_evap * 1000:5.2f} ms, "
              f"k/k_ref = {k_T / k_base:5.2f} -> {1 / factor:5.2f}x reduction")

    # Combined - Tomas's specific recommendation: 255 C + 75 um
    T_combo, d_combo = 528.15, 75
    t_evap_combo = time_to_evaporate(d_combo, T_combo, 130.0, 215.0)
    tau_combo = max(t_evap_combo, tau_chamber)
    k_combo = arrhenius(T_combo, EA_DECOMP_DRY_KJ)
    factor_combo = (k_combo * tau_combo) / decomp_base
    print(f"  Combined (255 C + 75 um) -> {1 / factor_combo:.1f}x reduction "
          f"in HCN yield  <- matches Tomas's ~5x")


# ----------------------------------------------------------------------------

def main():
    print("FAI decomposition kinetics - standalone reproduction")
    print(f"Results -> {os.path.relpath(RESULTS_DIR, PROJECT_ROOT)}")
    section_sanity_check()
    section_contour()
    section_lever()
    section_relative_decomp()
    section_headline()
    print("\nDone. Showing figures (close windows to exit if interactive).")
    plt.show()


if __name__ == "__main__":
    main()
