"""Extended physics for the FAI decomposition analysis — relaxes the
implicit assumptions in `fai_decomposition_kinetics.py` (Tomas's model).

Tomas's eight implicit assumptions:

  A1. Evaporation coefficient α = 1 (kinetically fastest case)
  A2. Particle remains at source temperature throughout evaporation
      (no evaporative-cooling feedback on the surface flux)
  A3. Particle starts at source temperature (no heat-up phase)
  A4. Monodisperse spherical particles of one diameter d
  A5. Small-conversion linearization: f_decomp ≈ k·τ (rather than 1 − e^(−kτ))
  A6. P_∞ = 0 in vacuum (perfect pumping, no back-streaming)
  A7. Constant ΔH_vap, ΔS_vap over the 230-280 °C range
  A8. Constant ρ_FAI (no thermal expansion)

The functions in this module each relax one or more of these and leave the
isothermal/α=1 analysis in `fai_decomposition_kinetics` intact for comparison.

Key new physics here is the **coupled energy-mass ODE** for a single particle:

  dT/dt = [σ ε (T_w⁴ − T⁴) − J_m(T) · ΔH_vap/M] · 3 / (ρ · r · Cp)
  dr/dt = − J_m(T) / ρ

with J_m(T) the temperature-dependent Hertz–Knudsen flux.
"""

# %%

from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from fai_decomposition_kinetics import (
    R, M_FAI, RHO_FAI,
    EA_DECOMP_DRY_KJ,
    vapor_pressure_Pa, hertz_knudsen_mass_flux, arrhenius,
)

SIGMA_SB = 5.670374419e-8  # Stefan-Boltzmann, W/m²/K⁴
CP_FAI_DEFAULT = 1200.0    # J/kg/K, typical for organic salts (no measured value for FAI)
EPS_FAI_DEFAULT = 0.5      # broadband emissivity, conservative guess for ionic salt powders


# ----------------------------------------------------------------------------
# A2 + A3: coupled energy-mass ODE (releases the isothermal-particle assumption)
# ----------------------------------------------------------------------------

def _particle_rhs(t, y, T_w, dH_kJ, dS_J_per_K, alpha, rho, cp, eps, M):
    """ODE RHS. State y = [T_p (K), r (m)]."""
    T_p, r = y
    if r <= 1e-9 or T_p <= 1.0:
        return np.array([0.0, 0.0])
    # Hertz-Knudsen flux at current particle T
    P_eq = vapor_pressure_Pa(T_p, dH_kJ, dS_J_per_K)
    J_m = alpha * P_eq / np.sqrt(2 * np.pi * M * R * T_p) * M
    # Energy balance: radiation in, evaporation latent heat out
    q_in = SIGMA_SB * eps * (T_w**4 - T_p**4)
    q_evap = J_m * dH_kJ * 1000.0 / M
    # Volumetric form
    dT_dt = (q_in - q_evap) * 3.0 / (rho * r * cp)
    dr_dt = -J_m / rho
    return np.array([dT_dt, dr_dt])


def simulate_particle(d_um, T_w_K, dH_kJ=130.0, dS_J_per_K=215.0,
                      alpha=1.0, T_initial_K=298.15,
                      rho=RHO_FAI, cp=CP_FAI_DEFAULT, eps=EPS_FAI_DEFAULT,
                      t_max=300.0, M=M_FAI, fraction_remaining=0.05):
    """Coupled energy + mass ODE for a single sphere.

    Returns
    -------
    t       : (n,) array of times (s)
    T_p     : (n,) array of particle temperatures (K)
    r       : (n,) array of radii (m)
    m_frac  : (n,) array of remaining mass fraction (= (r/r0)**3)
    t_95    : time at which 95 % mass loss is reached (s), or t_max if not reached
    """
    r0 = (d_um * 1e-6) / 2.0
    y0 = [T_initial_K, r0]
    r_target = r0 * fraction_remaining ** (1.0 / 3.0)

    def stop_evap(_t, y, *_args):
        return y[1] - r_target
    stop_evap.terminal = True
    stop_evap.direction = -1

    def stop_zero(_t, y, *_args):
        return y[1] - 1e-9
    stop_zero.terminal = True
    stop_zero.direction = -1

    sol = solve_ivp(
        _particle_rhs, [0, t_max], y0,
        args=(T_w_K, dH_kJ, dS_J_per_K, alpha, rho, cp, eps, M),
        method="LSODA", rtol=1e-7, atol=1e-13,
        events=[stop_evap, stop_zero],
        max_step=t_max / 200,
    )

    t = sol.t
    T_p = sol.y[0]
    r = sol.y[1]
    m_frac = (r / r0) ** 3
    if len(sol.t_events[0]) > 0:
        t_95 = float(sol.t_events[0][0])
    else:
        t_95 = float(t_max)
    return t, T_p, r, m_frac, t_95


def steady_state_T_radiative(T_w_K, dH_kJ=130.0, dS_J_per_K=215.0,
                              alpha=1.0, eps=EPS_FAI_DEFAULT, M=M_FAI):
    """Solve for the particle temperature where σε(T_w⁴ − T⁴) = J_m(T) ΔH/M.

    This is the *quasi-steady-state* particle temperature reached if radiation
    is the only heat source. Returns NaN if no root in (200, T_w − 0.1).
    """
    def imbalance(T_p):
        P_eq = vapor_pressure_Pa(T_p, dH_kJ, dS_J_per_K)
        J_m = alpha * P_eq / np.sqrt(2 * np.pi * M * R * T_p) * M
        q_in = SIGMA_SB * eps * (T_w_K**4 - T_p**4)
        q_evap = J_m * dH_kJ * 1000.0 / M
        return q_in - q_evap

    # Imbalance is positive at low T_p (rad ≫ evap) and negative near T_w
    try:
        return brentq(imbalance, 200.0, T_w_K - 0.1, maxiter=200, xtol=1e-3)
    except ValueError:
        return float("nan")


# ----------------------------------------------------------------------------
# A3 alone: pure heat-up time (no evaporation)
# ----------------------------------------------------------------------------

def heatup_time_radiative(d_um, T_w_K, T_initial_K=298.15,
                           eps=EPS_FAI_DEFAULT, rho=RHO_FAI, cp=CP_FAI_DEFAULT,
                           fraction=0.95, t_max=1e4):
    """Time for an isolated, non-evaporating sphere to reach `fraction` of
    (T_w − T_initial) by pure-radiation heat-up."""
    r = (d_um * 1e-6) / 2.0
    A_over_V = 3.0 / r
    target = T_initial_K + fraction * (T_w_K - T_initial_K)

    def dT(_t, T):
        return [SIGMA_SB * eps * (T_w_K**4 - T[0]**4) * A_over_V / (rho * cp)]

    def stop(_t, T):
        return T[0] - target
    stop.terminal = True; stop.direction = 1

    sol = solve_ivp(dT, [0, t_max], [T_initial_K], events=stop,
                    rtol=1e-8, atol=1e-4, max_step=t_max / 200)
    if len(sol.t_events[0]) > 0:
        return float(sol.t_events[0][0])
    return float(t_max)


# ----------------------------------------------------------------------------
# A5: exact non-linear decomposition fraction
# ----------------------------------------------------------------------------

def decomp_fraction_exact(T_K, tau_s, Ea_kJ=EA_DECOMP_DRY_KJ, A_pre=None,
                          T_ref_K=533.15, t_ref_s=0.020, f_ref=0.01):
    """Exact first-order decomposition fraction f = 1 − exp(−k·τ).

    Calibrated so that at the reference (T_ref, t_ref) the decomposition
    fraction equals `f_ref` (i.e. baseline yield ~1 %). This sets the
    Arrhenius pre-factor A implicitly.
    """
    if A_pre is None:
        # k(T_ref) · t_ref = -ln(1 - f_ref) ≈ f_ref for small f_ref
        k_ref_needed = -np.log(1.0 - f_ref) / t_ref_s
        A_pre = k_ref_needed * np.exp(Ea_kJ * 1000.0 / (R * T_ref_K))
    k = A_pre * np.exp(-Ea_kJ * 1000.0 / (R * np.asarray(T_K)))
    return 1.0 - np.exp(-k * np.asarray(tau_s))


# ----------------------------------------------------------------------------
# A4: log-normal particle size distribution
# ----------------------------------------------------------------------------

def lognormal_psd(d_um, d_50_um, sigma_g):
    """Mass-weighted log-normal probability density at diameter d_um.

    sigma_g is the geometric standard deviation (typical powders 1.3 – 2.0).
    For sigma_g <= 1.001 returns a narrow Gaussian centred on d_50 (the
    log-normal degenerates to a delta function at sigma_g = 1, which we
    approximate with a small Gaussian for numerical stability).
    """
    d = np.asarray(d_um, dtype=float)
    if sigma_g <= 1.001:
        s_gauss = 0.001 * d_50_um
        n = np.exp(-0.5 * ((d - d_50_um) / s_gauss) ** 2) / (s_gauss * np.sqrt(2 * np.pi))
    else:
        mu = np.log(d_50_um)
        s = np.log(sigma_g)
        # Mass-weighted: multiply number density by d^3 then renormalise
        n = (1.0 / (d * s * np.sqrt(2 * np.pi))) * np.exp(-((np.log(d) - mu) ** 2) / (2 * s ** 2))
    mass_weighted = n * d ** 3
    norm = np.trapezoid(mass_weighted, d) if hasattr(np, "trapezoid") else np.trapz(mass_weighted, d)
    return mass_weighted / norm


def psd_average_decomp(d_grid_um, T_K, tau_chamber_s, d_50_um, sigma_g,
                       dH_kJ=130.0, dS_J_per_K=215.0, alpha=1.0,
                       Ea_kJ=EA_DECOMP_DRY_KJ):
    """Mass-weighted average decomposition fraction over a log-normal PSD,
    using the isothermal Tomas model with `tau_eff = max(t_95(d, T), tau_chamber)`.
    """
    from fai_decomposition_kinetics import time_to_evaporate
    pdf_mass = lognormal_psd(d_grid_um, d_50_um, sigma_g)
    t_evap = time_to_evaporate(d_grid_um, T_K, dH_kJ, dS_J_per_K)
    tau_eff = np.maximum(t_evap, tau_chamber_s)
    f = decomp_fraction_exact(T_K, tau_eff, Ea_kJ=Ea_kJ)
    integrand = pdf_mass * f
    avg = np.trapezoid(integrand, d_grid_um) if hasattr(np, "trapezoid") else np.trapz(integrand, d_grid_um)
    return float(avg)


# ============================================================================
# v2 extensions — completes the assumption audit (A6, A7) and adds the physics
# the first pass left out: size-dependent radiative coupling, trajectory-coupled
# decomposition, particle shape, surface-catalysed channel, heat-up vs coupling
# mode, back-pressure, and the radiant feed-rate ceiling.
# ============================================================================

K_FAI_SOLID = 0.2          # W/m/K — thermal conductivity, typical organic salt
WIEN_UM_K = 2897.8         # Wien displacement constant, um*K


# ----------------------------------------------------------------------------
# Size-dependent emissivity (radiative coupling efficiency of small particles)
# ----------------------------------------------------------------------------

def eps_effective(d_um, T_K, eps_bulk=EPS_FAI_DEFAULT):
    """Effective broadband emissivity of a particle of diameter d at the thermal
    wavelength of temperature T.

    Bridges the Rayleigh limit (absorption efficiency ~ size parameter
    x = pi d / lambda, so eps_eff -> 0 as d -> 0) and the geometric limit
    (eps_eff -> eps_bulk for d >> lambda) with the Pade form

        eps_eff = eps_bulk * x / (1 + x),   x = pi d / lambda_Wien(T).

    This is a heuristic interpolation, not a Mie calculation — but it captures
    the one fact that matters for the design conclusion: particles smaller than
    a few microns couple to thermal radiation much worse than their bulk
    emissivity suggests.
    """
    lam_um = WIEN_UM_K / T_K
    x = np.pi * np.asarray(d_um, dtype=float) / lam_um
    return eps_bulk * x / (1.0 + x)


# ----------------------------------------------------------------------------
# A7: temperature-dependent enthalpy of sublimation (Kirchhoff)
# ----------------------------------------------------------------------------

def dH_vap_T(T_K, dH_ref_kJ=130.0, T_ref_K=533.15, dcp_J_mol_K=-100.0):
    """Kirchhoff's law: dH(T) = dH_ref + dcp (T - T_ref).

    dcp = cp(gas) - cp(solid) is negative for sublimation; -100 J/mol/K is a
    generous magnitude for an organic salt. Over the 230-280 C window this
    moves dH by < +-3 kJ/mol — well inside the +-10 kJ/mol band already swept,
    so A7 is absorbed by the existing sensitivity analysis.
    """
    return dH_ref_kJ + dcp_J_mol_K * (np.asarray(T_K) - T_ref_K) / 1000.0


# ----------------------------------------------------------------------------
# A6: chamber back-pressure from the pumping budget
# ----------------------------------------------------------------------------

def chamber_pressure_pa(feed_g_per_min, S_pump_l_s, T_K=533.15, M=M_FAI):
    """Steady-state FAI partial pressure if a mass feed rate is volatilised into
    a chamber pumped at speed S (ideal-gas throughput balance):

        P_inf = n_dot R T / S
    """
    n_dot = (feed_g_per_min / 60.0 / 1000.0) / M        # mol/s
    S = S_pump_l_s / 1000.0                              # m^3/s
    return n_dot * R * T_K / S


# ----------------------------------------------------------------------------
# Radiant feed-rate ceiling (power budget of a radiation-only source)
# ----------------------------------------------------------------------------

def feed_rate_ceiling_kg_h_m2(T_w_K, T_p_K=None, eps=EPS_FAI_DEFAULT,
                              dH_kJ=130.0, M=M_FAI):
    """Maximum sustainable evaporation rate per m^2 of radiating wall:
    every kg of FAI carries away dH/M J, and radiation can deliver at most
    sigma eps (T_w^4 - T_p^4) W/m^2.
    """
    if T_p_K is None:
        T_p_K = steady_state_T_radiative(T_w_K, dH_kJ=dH_kJ, eps=eps)
    q_net = SIGMA_SB * eps * (T_w_K**4 - T_p_K**4)       # W/m^2
    m_dot = q_net / (dH_kJ * 1000.0 / M)                  # kg/s/m^2
    return m_dot * 3600.0


# ----------------------------------------------------------------------------
# Heat-up time vs coupling mode (caveat 1) — lumped capacitance + Biot check
# ----------------------------------------------------------------------------

def h_rad_linearized(T_w_K, T_p_K=298.15, eps=EPS_FAI_DEFAULT):
    """Linearised radiative coefficient h_rad = eps sigma (T_w^2+T_p^2)(T_w+T_p)."""
    return eps * SIGMA_SB * (T_w_K**2 + T_p_K**2) * (T_w_K + T_p_K)


def heatup_time_lumped(d_um, T_w_K, h_W_m2K, T_initial_K=298.15,
                       rho=RHO_FAI, cp=CP_FAI_DEFAULT, fraction=0.95):
    """Lumped-capacitance heat-up time to `fraction` of (T_w - T0) under a
    generic constant heat-transfer coefficient h:

        tau = rho cp (d/6) / h ,   t_f = -tau ln(1 - fraction)

    Pass h = h_rad_linearized(...) for radiation-only, a gas-conduction h for
    carrier-gas coupling, or ~10^3-10^4 W/m^2/K for wall contact. Valid when
    Bi = h (d/6) / k_solid < 0.1 (check with biot_number)."""
    L_c = (d_um * 1e-6) / 6.0
    tau = rho * cp * L_c / h_W_m2K
    return -tau * np.log(1.0 - fraction)


def biot_number(d_um, h_W_m2K, k_solid=K_FAI_SOLID):
    """Bi = h L_c / k_solid with L_c = d/6 (sphere)."""
    return h_W_m2K * (np.asarray(d_um, dtype=float) * 1e-6 / 6.0) / k_solid


# ----------------------------------------------------------------------------
# v2 coupled ODE: + back-pressure, + eps_eff(d), + sphericity, + trajectory-
# coupled decomposition (the Damkohler integral I = ∫ k(T_p(t)) dt)
# ----------------------------------------------------------------------------

def _decomp_A_pre(Ea_kJ, T_ref_K=533.15, t_ref_s=0.020, f_ref=0.01):
    """Arrhenius prefactor calibrated exactly as decomp_fraction_exact."""
    k_ref = -np.log(1.0 - f_ref) / t_ref_s
    return k_ref * np.exp(Ea_kJ * 1000.0 / (R * T_ref_K))


def _particle_rhs_v2(t, y, T_w, dH_kJ, dS, alpha, rho, cp, eps_bulk, M,
                     P_inf, psi, size_eps, Ea_kJ, A_pre):
    """State y = [T_p, r, I] with I the cumulative decomposition integral."""
    T_p, r, _I = y
    if r <= 1e-9 or T_p <= 1.0:
        return np.array([0.0, 0.0, 0.0])
    d_um = 2.0 * r * 1e6
    P_eq = vapor_pressure_Pa(T_p, dH_kJ, dS)
    # A6: net flux against the chamber background partial pressure
    J_m = alpha * max(P_eq - P_inf, 0.0) / np.sqrt(2 * np.pi * M * R * T_p) * M
    eps = eps_effective(d_um, T_w, eps_bulk) if size_eps else eps_bulk
    q_in = SIGMA_SB * eps * (T_w**4 - T_p**4)
    q_evap = J_m * dH_kJ * 1000.0 / M
    # Sphericity psi < 1 raises A/V by 1/psi (d is the Sauter diameter d_32)
    dT_dt = (q_in - q_evap) * 3.0 / (rho * r * psi * cp)
    dr_dt = -J_m / (rho * psi)
    dI_dt = A_pre * np.exp(-Ea_kJ * 1000.0 / (R * T_p))
    return np.array([dT_dt, dr_dt, dI_dt])


def simulate_particle_v2(d_um, T_w_K, dH_kJ=130.0, dS_J_per_K=215.0,
                         alpha=1.0, T_initial_K=298.15,
                         rho=RHO_FAI, cp=CP_FAI_DEFAULT, eps=EPS_FAI_DEFAULT,
                         P_inf_pa=0.0, psi=1.0, size_dependent_eps=False,
                         Ea_kJ=EA_DECOMP_DRY_KJ,
                         t_max=300.0, M=M_FAI, fraction_remaining=0.05):
    """Coupled energy / mass / decomposition ODE for a single (possibly
    non-spherical) particle in vacuum-with-background-pressure.

    New relative to simulate_particle:
      * P_inf_pa            — A6: finite FAI background pressure
      * psi                 — sphericity; d_um is then the Sauter diameter d_32
      * size_dependent_eps  — use eps_effective(d, T_w) instead of bulk eps
      * Ea_kJ               — decomposition barrier (pass ~150 for the
                              surface-catalysed / wet channel)
      * third ODE state I(t) = ∫ k(T_p(t')) dt'  →  the *trajectory-coupled*
        decomposition fraction f = 1 - exp(-I), instead of evaluating k at a
        single assumed temperature.

    Returns
    -------
    t, T_p, r, m_frac, t_95, f_traj
        f_traj = decomposition fraction accumulated along the real T_p(t)
        trajectory up to t_95 (or t_max if 95 % evaporation is not reached).
    """
    r0 = (d_um * 1e-6) / 2.0
    A_pre = _decomp_A_pre(Ea_kJ)
    r_target = r0 * fraction_remaining ** (1.0 / 3.0)

    def stop_evap(_t, y, *_a):
        return y[1] - r_target
    stop_evap.terminal = True
    stop_evap.direction = -1

    sol = solve_ivp(
        _particle_rhs_v2, [0, t_max], [T_initial_K, r0, 0.0],
        args=(T_w_K, dH_kJ, dS_J_per_K, alpha, rho, cp, eps, M,
              P_inf_pa, psi, size_dependent_eps, Ea_kJ, A_pre),
        method="LSODA", rtol=1e-7, atol=1e-13,
        events=[stop_evap], max_step=t_max / 200,
    )
    t = sol.t
    T_p = sol.y[0]
    r = sol.y[1]
    m_frac = (r / r0) ** 3
    t_95 = float(sol.t_events[0][0]) if len(sol.t_events[0]) > 0 else float(t_max)
    f_traj = float(1.0 - np.exp(-sol.y[2][-1]))
    return t, T_p, r, m_frac, t_95, f_traj


# ----------------------------------------------------------------------------
# Self-test
# ----------------------------------------------------------------------------

if __name__ == "__main__":
    print("=== A2+A3: Energy balance, eps=0.5, alpha=1, 200 um at 260 C ===")
    t, T, r, mf, t95 = simulate_particle(200, 533.15, alpha=1.0, eps=0.5)
    print(f"  t_95 (energy-balance) = {t95:.3f} s  (Tomas isothermal: ~0.020 s)")
    print(f"  T_p at t_95           = {T[-1]:.1f} K = {T[-1]-273.15:.1f} C")
    print(f"  Steady-state T_p      = {steady_state_T_radiative(533.15, eps=0.5)-273.15:.1f} C")
    print()
    print("=== A3: pure radiative heat-up to 95% of dT, 100 um, T_w = 533 K ===")
    print(f"  t_heatup = {heatup_time_radiative(100, 533.15):.3f} s")
    print()
    print("=== A5: non-linear decomposition at baseline ===")
    f_lin = arrhenius(533.15, 250.0) * 0.020 * 1.0   # not normalised; for shape only
    f_exact = decomp_fraction_exact(533.15, 0.020)
    print(f"  Linear-limit (Tomas):  k*tau scaled = {f_lin:.3e}")
    print(f"  Exact 1-exp(-k*tau):   f_exact      = {f_exact:.3f}")
    print()
    print("=== v2: trajectory-coupled decomposition, 200 um, 260 C walls ===")
    t, T, r, mf, t95, f_traj = simulate_particle_v2(200, 533.15, alpha=1.0, eps=0.5)
    f_iso = decomp_fraction_exact(533.15, t95)
    print(f"  t_95 = {t95:.2f} s | f_traj = {f_traj:.4f} vs f_iso(T_w, t_95) = {f_iso:.4f}"
          f"  -> cooling suppression = {f_iso / max(f_traj, 1e-300):.1f}x")
    _, _, _, _, _, f_cat = simulate_particle_v2(200, 533.15, alpha=1.0, eps=0.5, Ea_kJ=150.0)
    print(f"  catalytic channel (Ea=150): f_traj = {f_cat:.4f}")
    print()
    print("=== v2: size-dependent emissivity at 533 K ===")
    for d in (1, 3, 10, 50, 200):
        print(f"  d = {d:>4} um  ->  eps_eff = {eps_effective(d, 533.15):.3f}  (bulk 0.5)")
    print()
    print("=== v2: A6 back-pressure & A7 Kirchhoff ===")
    P_inf = chamber_pressure_pa(1.0, 500.0)
    P_eq = vapor_pressure_Pa(533.15, 130.0, 215.0)
    print(f"  P_inf (1 g/min, 500 L/s) = {P_inf:.2f} Pa vs P_eq(260 C) = {P_eq:.0f} Pa"
          f"  ({100 * P_inf / P_eq:.2f} % throttle)")
    print(f"  dH(230 C) = {dH_vap_T(503.15):.1f} | dH(280 C) = {dH_vap_T(553.15):.1f} kJ/mol")
    print()
    print("=== v2: heat-up vs coupling mode, 100 um to 95 % of dT ===")
    h_r = h_rad_linearized(533.15)
    for label, h in [("radiation-only", h_r), ("gas 1 torr (~50 W/m2K)", 50.0),
                     ("wall contact (~2000 W/m2K)", 2000.0)]:
        print(f"  {label:28s} h = {h:7.1f} -> t_95 = {heatup_time_lumped(100, 533.15, h)*1000:9.1f} ms"
              f"  (Bi = {biot_number(100, h):.3f})")
    print()
    print("=== v2: radiant feed-rate ceiling at 260 C walls ===")
    print(f"  {feed_rate_ceiling_kg_h_m2(533.15):.2f} kg/h per m^2 of wall (eps=0.5)")

# %%
