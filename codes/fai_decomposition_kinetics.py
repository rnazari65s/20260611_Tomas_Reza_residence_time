"""Physics module replicating Tomas's FAI decomposition kinetics analysis.

Combines:
  - Clausius–Clapeyron equilibrium vapor pressure
  - Hertz–Knudsen free-molecular evaporation flux (vacuum, alpha = 1)
  - Shrinking-sphere particle evaporation with constant surface flux
  - Unimolecular Arrhenius decomposition of the gas-phase formamidinium cation

All quantities are in SI base units unless suffixed otherwise. ΔH inputs accept
kJ/mol for ergonomics and are converted internally.

References for the constants:
  - M_FAI: formamidinium iodide HC(=NH)NH2·HI, CH5IN2, 171.97 g/mol
  - rho_FAI: ~2.5 g/cm^3 (literature crystal density)
  - Ea_decomp: 250 kJ/mol (Latini 2021 J. Phys. Chem. C, neat FAI bulk channel)
  - Ea_decomp_wet: ~150 kJ/mol (water-catalysed surface channel)
  - dH_vap, dS_vap: 130 kJ/mol / 215 J/mol·K is the workbook value;
    sensitivity is explored at +/-10 kJ/mol with proportionally scaled dS.
"""

# %%

from __future__ import annotations

import numpy as np

R = 8.314          # J/mol/K
M_FAI = 0.17197    # kg/mol — molar mass of FAI
RHO_FAI = 2500.0   # kg/m^3 — bulk crystal density
P0_ATM = 101325.0  # Pa     — reference pressure for Clausius–Clapeyron

EA_DECOMP_DRY_KJ = 250.0   # kJ/mol — gas-phase unimolecular HCN formation
EA_DECOMP_WET_KJ = 150.0   # kJ/mol — water-catalysed channel


def vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K, P0=P0_ATM):
    """Clausius–Clapeyron vapor pressure (Pa).

    ln(P_eq / P0) = dS/R - dH/(R T)
    """
    dH = np.asarray(dH_kJ) * 1000.0
    lnP_over_P0 = np.asarray(dS_J_per_K) / R - dH / (R * np.asarray(T_K))
    return P0 * np.exp(lnP_over_P0)


def hertz_knudsen_mass_flux(T_K, P_eq, M=M_FAI, alpha=1.0, P_inf=0.0):
    """Free-molecular mass flux (kg/m^2/s) from a flat surface into vacuum.

    J_mol = alpha (P_eq - P_inf) / sqrt(2 pi M R T)
    J_m   = J_mol * M
    """
    J_mol = alpha * (P_eq - P_inf) / np.sqrt(2.0 * np.pi * M * R * np.asarray(T_K))
    return J_mol * M


def shrinking_sphere_dr_dt(T_K, dH_kJ, dS_J_per_K, rho=RHO_FAI):
    """Radial recession rate dr/dt = -J_m / rho (m/s)."""
    P_eq = vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K)
    J_m = hertz_knudsen_mass_flux(T_K, P_eq)
    return J_m / rho


def time_to_evaporate(d_um, T_K, dH_kJ, dS_J_per_K,
                     fraction_remaining=0.05, rho=RHO_FAI):
    """Time (s) for a sphere of diameter d_um to shrink to a given volume fraction.

    For a shrinking sphere with surface-controlled, T-only flux J_m(T):
        dr/dt = -J_m / rho     (independent of r)
        r(t)  = r0 - (J_m/rho) t

    Time to reach mass/volume fraction f_v:
        r/r0 = f_v**(1/3)
        t    = (1 - f_v**(1/3)) * r0 * rho / J_m
    """
    r0 = (np.asarray(d_um) * 1e-6) / 2.0
    P_eq = vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K)
    J_m = hertz_knudsen_mass_flux(T_K, P_eq)
    factor = 1.0 - float(fraction_remaining) ** (1.0 / 3.0)
    return factor * r0 * rho / J_m


def arrhenius(T_K, Ea_kJ, A=1.0):
    """Arrhenius rate exp(-Ea/RT) (relative units when A=1)."""
    return A * np.exp(-np.asarray(Ea_kJ) * 1000.0 / (R * np.asarray(T_K)))


def relative_decomposition(T_K, residence_time_s, Ea_kJ=EA_DECOMP_DRY_KJ,
                          T_ref_K=533.15, t_ref_s=0.020):
    """Decomposition fraction normalised to baseline (T_ref, t_ref).

    Assumes first-order kinetics in the small-conversion limit, so
    fraction_decomposed ≈ k(T) * t_residence, which gives
    relative = [k(T)/k(T_ref)] * [t/t_ref].
    """
    k_ratio = np.exp(
        -Ea_kJ * 1000.0 / R * (1.0 / np.asarray(T_K) - 1.0 / T_ref_K)
    )
    return k_ratio * (np.asarray(residence_time_s) / t_ref_s)


def reference_flux_at_260C(dH_kJ=130.0, dS_J_per_K=215.0):
    """Sanity check — should return ~7.75 kg/m^2/s, matching Tomas's slide."""
    T_K = 533.15  # 260 C
    P_eq = vapor_pressure_Pa(T_K, dH_kJ, dS_J_per_K)
    J_m = hertz_knudsen_mass_flux(T_K, P_eq)
    return float(P_eq), float(J_m)


if __name__ == "__main__":
    # Self-check: print the calculation Tomas shows on the "Supporting math" slide
    P_eq, J_m = reference_flux_at_260C()
    print(f"At T = 260 C, dH = 130 kJ/mol, dS = 215 J/mol/K:")
    print(f"  P_eq = {P_eq:.1f} Pa   (Tomas: ~3118 Pa)")
    print(f"  J_m  = {J_m:.2f} kg/m^2/s (Tomas: ~7.75 kg/m^2/s)")
    t_20 = time_to_evaporate(d_um=200, T_K=533.15, dH_kJ=130.0, dS_J_per_K=215.0)
    print(f"  t_95%(200 um, 260 C) = {t_20*1000:.1f} ms (Tomas: ~20 ms)")

# %%
