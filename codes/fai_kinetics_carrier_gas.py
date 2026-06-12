"""Carrier-gas (N2) extension of the FAI evaporation / decomposition analysis.

Companion to `fai_kinetics_extended.py`. That module showed that a *free-flying*
FAI particle in **pure vacuum** cools dramatically by evaporative self-cooling
(radiation alone cannot re-supply the latent heat), so the 200 µm / 260 °C
evaporation time balloons from Tomas's isothermal 20 ms to ~88 s.

This module adds the **N2 carrier gas** the real source actually uses:

  * Gas temperature  T_g ~ 260 C  (same as the source)
  * Wall temperature T_w ~ 250-260 C
  * System pressure  swept over 1 torr -> 50 mtorr -> 2e-3 mtorr

The carrier gas adds a second heat-input channel (gas-phase conduction) that is
absent in vacuum, and it changes the evaporation transport (free-molecular
Hertz-Knudsen at low P -> Stefan/diffusion-limited as P rises). Both effects are
strong functions of the Knudsen number Kn = lambda / d.

All baseline physics (Clausius-Clapeyron, Hertz-Knudsen, shrinking sphere,
Arrhenius) is imported unchanged from `fai_decomposition_kinetics`; the vacuum
energy-balance constants come from `fai_kinetics_extended`. Those two modules are
left completely intact.

Heat / mass model used here (single sphere, gas and walls at the source T):

  dT_p/dt = [ sigma*eps*(T_w^4 - T_p^4)              # radiation in
            + h_gas(d,P,T_g) * (T_g - T_p)           # gas conduction in
            - J(T_p,P,d) * dH_vap/M ] * 3/(rho r Cp) # latent heat out
  dr/dt   = -J(T_p,P,d) / rho

with
  h_gas : series interpolation of continuum (Nu=2) and free-molecular conduction
  J     : series interpolation of Hertz-Knudsen and diffusion-limited evaporation
"""

from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from fai_decomposition_kinetics import (
    R, M_FAI, RHO_FAI,
    vapor_pressure_Pa, hertz_knudsen_mass_flux,
)
from fai_kinetics_extended import (
    SIGMA_SB, CP_FAI_DEFAULT, EPS_FAI_DEFAULT,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

K_B = 1.380649e-23           # Boltzmann constant, J/K

# N2 carrier gas
M_N2 = 0.0280134             # kg/mol
GAMMA_N2 = 1.40              # diatomic heat-capacity ratio
R_S_N2 = R / M_N2            # specific gas constant, J/kg/K
D_COLL_N2 = 3.74e-10         # collision diameter, m (mean-free-path calc)
SIGMA_LJ_N2 = 3.798          # Lennard-Jones sigma, Angstrom (Chapman-Enskog)

# FAI vapour (formamidinium iodide) - molecular-size estimate for diffusion
SIGMA_LJ_FAI = 5.5           # Angstrom, order-of-magnitude estimate (no measured value)
M_FAI_G = M_FAI * 1000.0     # g/mol

ALPHA_T_DEFAULT = 1.0        # thermal accommodation coefficient (full accommodation)

# unit helpers
TORR_TO_PA = 133.322
MTORR_TO_PA = 0.133322

# The three operating pressures requested
P_OPERATING_PA = {
    "1 torr": 1.0 * TORR_TO_PA,           # 133.3 Pa
    "50 mtorr": 50.0 * MTORR_TO_PA,       # 6.67 Pa
    "2e-3 mtorr": 2e-3 * MTORR_TO_PA,     # 2.67e-4 Pa
}


# N2 dynamic viscosity (Sutherland)
MU_N2_REF = 1.78e-5          # Pa*s at 300 K
T_MU_REF = 300.0             # K
S_MU_N2 = 111.0              # Sutherland constant, K


# ---------------------------------------------------------------------------
# Gas transport properties
# ---------------------------------------------------------------------------

def viscosity_N2(T_K):
    """N2 dynamic viscosity (Pa*s), Sutherland's law."""
    T_K = np.asarray(T_K, dtype=float)
    return MU_N2_REF * (T_K / T_MU_REF) ** 1.5 * (T_MU_REF + S_MU_N2) / (T_K + S_MU_N2)

def mean_free_path(P_pa, T_K, d_coll=D_COLL_N2):
    """N2 mean free path (m): lambda = k_B T / (sqrt(2) pi d^2 P)."""
    P_pa = np.asarray(P_pa, dtype=float)
    return K_B * T_K / (np.sqrt(2.0) * np.pi * d_coll**2 * P_pa)


def knudsen_number(d_um, P_pa, T_K, d_coll=D_COLL_N2):
    """Kn = lambda / d (particle diameter). Kn<<1 continuum, Kn>>1 free molecular."""
    lam = mean_free_path(P_pa, T_K, d_coll)
    return lam / (np.asarray(d_um, dtype=float) * 1e-6)


def k_gas_N2(T_K):
    """N2 thermal conductivity (W/m/K), power-law fit anchored to data.

    k(300 K) ~ 0.0259, k(533 K) ~ 0.0407 W/m/K (NIST). The exponent 0.77
    reproduces the 300-600 K range to within ~2 %.
    """
    return 0.0241 * (np.asarray(T_K, dtype=float) / 273.15) ** 0.77


def diffusion_coeff_FAI_in_N2(T_K, P_pa, omega=1.0):
    """Binary diffusion coefficient of FAI vapour in N2 (m^2/s), Chapman-Enskog.

    D[cm^2/s] = 0.0018583 * sqrt(T^3 (1/M_A + 1/M_B)) / (P[atm] sigma_AB^2 Omega)

    sigma_AB is the arithmetic-mean Lennard-Jones diameter; Omega is the
    collision integral (~1 at these reduced temperatures). The FAI molecular
    size is an order-of-magnitude estimate, so D is good to a factor ~2 - which
    is immaterial to the conclusions (heat transfer, not diffusion, dominates).
    """
    P_atm = np.asarray(P_pa, dtype=float) / 101325.0
    sigma_AB = 0.5 * (SIGMA_LJ_FAI + SIGMA_LJ_N2)
    M_N2_G = M_N2 * 1000.0  # 28.0134 g/mol
    num = 0.0018583 * np.sqrt(T_K**3 * (1.0 / M_FAI_G + 1.0 / M_N2_G))
    D_cm2s = num / (P_atm * sigma_AB**2 * omega)
    return D_cm2s * 1e-4  # -> m^2/s


# ---------------------------------------------------------------------------
# Gas-phase heat transfer coefficient (continuum <-> free molecular)
# ---------------------------------------------------------------------------

def h_continuum(d_um, T_g_K):
    """Continuum conduction to an entrained sphere, Nu = 2: h = 2 k_gas / d."""
    d = np.asarray(d_um, dtype=float) * 1e-6
    return 2.0 * k_gas_N2(T_g_K) / d


def h_free_molecular(P_pa, T_g_K, gamma=GAMMA_N2, alpha_T=ALPHA_T_DEFAULT):
    """Free-molecular gas conduction coefficient (W/m^2/K):

        h_fm = alpha_T * (gamma+1)/(gamma-1) * P * sqrt(R_s/(8 pi T_g))

    Independent of particle size; linear in pressure.
    """
    P_pa = np.asarray(P_pa, dtype=float)
    return (alpha_T * (gamma + 1.0) / (gamma - 1.0)
            * P_pa * np.sqrt(R_S_N2 / (8.0 * np.pi * T_g_K)))


def gas_heat_transfer_coeff(d_um, P_pa, T_g_K, alpha_T=ALPHA_T_DEFAULT):
    """Effective gas->particle heat-transfer coefficient (W/m^2/K), interpolating
    the continuum and free-molecular limits as series resistances:

        1/h = 1/h_cont + 1/h_fm

    -> h -> h_fm   at low pressure (free molecular controls)
    -> h -> h_cont at high pressure (continuum conduction controls).
    """
    hc = h_continuum(d_um, T_g_K)
    hf = h_free_molecular(P_pa, T_g_K, alpha_T=alpha_T)
    return 1.0 / (1.0 / hc + 1.0 / hf)


# ---------------------------------------------------------------------------
# Gas-modified evaporation flux (Hertz-Knudsen <-> diffusion limited)
# ---------------------------------------------------------------------------

def evaporation_flux(T_p_K, P_pa, d_um, dH_kJ=130.0, dS_J_per_K=215.0,
                     alpha=1.0):
    """Surface mass flux (kg/m^2/s) interpolating free-molecular (Hertz-Knudsen)
    and continuum diffusion-limited evaporation as series resistances.

        J_HK   = alpha P_eq sqrt(M/(2 pi R T))           (size independent)
        J_diff = D M P_eq / (R T r)                      (~1/r, Stefan/Maxwell)
        1/J    = 1/J_HK + 1/J_diff

    At the low operating pressures the FAI partial pressure near the surface is
    comparable to or larger than the N2 background, so J -> J_HK (free
    molecular); J_diff only bites near/above ~1 torr.
    """
    P_eq = vapor_pressure_Pa(T_p_K, dH_kJ, dS_J_per_K)
    J_hk = alpha * P_eq * np.sqrt(M_FAI / (2.0 * np.pi * R * T_p_K))
    r = (np.asarray(d_um, dtype=float) * 1e-6) / 2.0
    D = diffusion_coeff_FAI_in_N2(T_p_K, P_pa)
    J_diff = D * M_FAI * P_eq / (R * T_p_K * r)
    return 1.0 / (1.0 / J_hk + 1.0 / J_diff)


# ---------------------------------------------------------------------------
# Coupled energy + mass ODE WITH carrier gas
# ---------------------------------------------------------------------------

def _rhs_gas(t, y, T_w, T_g, P_pa, dH_kJ, dS, alpha, rho, cp, eps, alpha_T):
    T_p, r = y
    if r <= 1e-9 or T_p <= 1.0:
        return np.array([0.0, 0.0])
    d_um = 2.0 * r * 1e6
    J = evaporation_flux(T_p, P_pa, d_um, dH_kJ, dS, alpha)
    h_gas = gas_heat_transfer_coeff(d_um, P_pa, T_g, alpha_T)
    q_rad = SIGMA_SB * eps * (T_w**4 - T_p**4)
    q_gas = h_gas * (T_g - T_p)
    q_evap = J * dH_kJ * 1000.0 / M_FAI
    dT_dt = (q_rad + q_gas - q_evap) * 3.0 / (rho * r * cp)
    dr_dt = -J / rho
    return np.array([dT_dt, dr_dt])


def simulate_particle_gas(d_um, T_w_K, P_pa, T_g_K=None, dH_kJ=130.0,
                          dS_J_per_K=215.0, alpha=1.0, T_initial_K=None,
                          rho=RHO_FAI, cp=CP_FAI_DEFAULT, eps=EPS_FAI_DEFAULT,
                          alpha_T=ALPHA_T_DEFAULT, t_max=300.0,
                          fraction_remaining=0.05):
    """Coupled T_p(t), r(t) for a single sphere in N2 at pressure P_pa.

    Gas and walls default to the same temperature (T_g = T_w); the particle
    starts at the gas temperature unless overridden.

    Returns t, T_p, r, m_frac, t_95 (same signature as
    fai_kinetics_extended.simulate_particle).
    """
    if T_g_K is None:
        T_g_K = T_w_K
    if T_initial_K is None:
        T_initial_K = T_g_K
    r0 = (d_um * 1e-6) / 2.0
    r_target = r0 * fraction_remaining ** (1.0 / 3.0)

    def stop_evap(_t, y, *_a):
        return y[1] - r_target
    stop_evap.terminal = True
    stop_evap.direction = -1

    sol = solve_ivp(
        _rhs_gas, [0, t_max], [T_initial_K, r0],
        args=(T_w_K, T_g_K, P_pa, dH_kJ, dS_J_per_K, alpha, rho, cp, eps, alpha_T),
        method="LSODA", rtol=1e-7, atol=1e-13,
        events=[stop_evap], max_step=t_max / 200,
    )
    t = sol.t
    T_p = sol.y[0]
    r = sol.y[1]
    m_frac = (r / r0) ** 3
    t_95 = float(sol.t_events[0][0]) if len(sol.t_events[0]) > 0 else float(t_max)
    return t, T_p, r, m_frac, t_95


def steady_state_T_gas(d_um, T_w_K, P_pa, T_g_K=None, dH_kJ=130.0,
                       dS_J_per_K=215.0, alpha=1.0, eps=EPS_FAI_DEFAULT,
                       alpha_T=ALPHA_T_DEFAULT):
    """Particle temperature where radiation + gas conduction = evaporative load:

        sigma eps (T_w^4 - T_p^4) + h_gas (T_g - T_p) = J(T_p) dH/M

    Returns NaN if no root in (200, T_w - 0.05) K.
    """
    if T_g_K is None:
        T_g_K = T_w_K

    def imbalance(T_p):
        J = evaporation_flux(T_p, P_pa, d_um, dH_kJ, dS_J_per_K, alpha)
        q_rad = SIGMA_SB * eps * (T_w_K**4 - T_p**4)
        q_gas = gas_heat_transfer_coeff(d_um, P_pa, T_g_K, alpha_T) * (T_g_K - T_p)
        q_evap = J * dH_kJ * 1000.0 / M_FAI
        return q_rad + q_gas - q_evap

    try:
        return brentq(imbalance, 200.0, T_w_K - 0.05, maxiter=200, xtol=1e-3)
    except ValueError:
        return float("nan")


# ---------------------------------------------------------------------------
# Real flow channel: rectangular duct, isothermal laminar compressible flow
# ---------------------------------------------------------------------------

def hydraulic_diameter_rect(a_m, b_m):
    """Hydraulic diameter of a rectangular duct, D_h = 4A/P = 2ab/(a+b)."""
    return 2.0 * a_m * b_m / (a_m + b_m)


def fRe_rect(aspect):
    """Darcy friction-factor * Reynolds product (f_Darcy * Re, based on D_h) for
    fully-developed laminar flow in a rectangular duct (Shah & London).

    `aspect` = short/long side in [0, 1]. Limits: 96 for parallel plates
    (aspect -> 0), ~63 for a 1:2 rectangle, 56.9 for a square (aspect = 1).
    """
    ar = float(aspect)
    poly = (1 - 1.3553*ar + 1.9467*ar**2 - 1.7012*ar**3
            + 0.9564*ar**4 - 0.2537*ar**5)
    return 96.0 * poly


def channel_flow(p_in_pa, p_out_pa, L_m, a_m, b_m, T_K, n=400):
    """Isothermal laminar compressible flow of N2 in a rectangular duct.

    Friction-dominated (low-Mach) approximation: the streamwise pressure obeys
    d(p^2)/dx = const, so p(x) = sqrt(p_in^2 - (p_in^2 - p_out^2) x/L), and the
    mass flux G [kg/m^2/s] follows from

        p_in^2 - p_out^2 = G * R_s * T * (fRe) * mu * L / D_h^2.

    Returns a dict with hydraulic diameter, f*Re, viscosity, mass flux G, the
    inlet/outlet velocities, the channel Reynolds number, the gas residence time
    (integral of dx/u along the duct), and the volumetric/mass throughput.
    """
    Dh = hydraulic_diameter_rect(a_m, b_m)
    aspect = min(a_m, b_m) / max(a_m, b_m)
    fRe = fRe_rect(aspect)
    mu = viscosity_N2(T_K)
    Rs = R_S_N2
    A = a_m * b_m
    G = (p_in_pa**2 - p_out_pa**2) * Dh**2 / (Rs * T_K * fRe * mu * L_m)  # kg/m^2/s
    x = np.linspace(0.0, L_m, n)
    p_x = np.sqrt(np.maximum(p_in_pa**2 - (p_in_pa**2 - p_out_pa**2) * x / L_m, 1e-9))
    u_x = G * Rs * T_K / p_x                # local velocity (continuity, isothermal)
    _trapz = np.trapezoid if hasattr(np, "trapezoid") else np.trapz
    t_res = _trapz(1.0 / u_x, x)            # residence time = integral dx/u
    rho_in = p_in_pa / (Rs * T_K)
    Re = G * Dh / mu
    return {
        "D_h_mm": Dh * 1e3, "fRe": fRe, "mu": mu, "G": G,
        "u_in": u_x[0], "u_out": u_x[-1], "Re": Re, "t_res_s": float(t_res),
        "mdot_kg_s": G * A, "sccm": G * A / (M_N2) * 22414.0 * 60.0 / 1000.0,
        "mach_out": u_x[-1] / np.sqrt(GAMMA_N2 * Rs * T_K),
    }


# ===========================================================================
# v2 extensions — particle-gas momentum coupling (does the residence-time lever
# even work at these pressures?), heat-up time with gas conduction, product
# back-diffusion shell (reversibility, caveat 5), and trajectory-coupled
# decomposition mirroring fai_kinetics_extended.simulate_particle_v2.
# ===========================================================================

from fai_kinetics_extended import _decomp_A_pre, heatup_time_lumped, h_rad_linearized
from fai_decomposition_kinetics import EA_DECOMP_DRY_KJ

G_GRAV = 9.80665             # m/s^2
M_HCN = 0.027026             # kg/mol
M_NH3 = 0.017031             # kg/mol


# ---------------------------------------------------------------------------
# Particle-gas momentum coupling: slip, settling, Stokes number
# ---------------------------------------------------------------------------

def cunningham_slip(d_um, P_pa, T_K):
    """Cunningham slip correction Cc = 1 + Kn_p (1.257 + 0.4 exp(-1.1/Kn_p))
    with the particle Knudsen number Kn_p = 2 lambda / d. At the low operating
    pressures Cc >> 1: the gas barely drags the particle at all."""
    lam = mean_free_path(P_pa, T_K)
    d = np.asarray(d_um, dtype=float) * 1e-6
    kn_p = 2.0 * lam / d
    return 1.0 + kn_p * (1.257 + 0.4 * np.exp(-1.1 / np.clip(kn_p, 1e-12, None)))


def particle_response_time(d_um, P_pa, T_K, rho_p=RHO_FAI):
    """Momentum response time tau_p = rho_p d^2 Cc / (18 mu) — the timescale on
    which drag couples the particle to the gas velocity."""
    d = np.asarray(d_um, dtype=float) * 1e-6
    return rho_p * d**2 * cunningham_slip(d_um, P_pa, T_K) / (18.0 * viscosity_N2(T_K))


def settling_velocity(d_um, P_pa, T_K, rho_p=RHO_FAI):
    """Slip-corrected Stokes terminal settling velocity (m/s)."""
    return particle_response_time(d_um, P_pa, T_K, rho_p) * G_GRAV


def stokes_number(d_um, P_pa, T_K, U_gas, L_char, rho_p=RHO_FAI):
    """Stk = tau_p U / L. Stk << 1: particle rides the gas (residence time =
    gas residence time). Stk >> 1: ballistic — the gas cannot steer it and the
    residence-time lever is set by injection velocity / gravity instead."""
    return particle_response_time(d_um, P_pa, T_K, rho_p) * U_gas / L_char


# ---------------------------------------------------------------------------
# Heat-up time including gas conduction (caveat 1 with the carrier gas)
# ---------------------------------------------------------------------------

def heatup_time_gas(d_um, P_pa, T_w_K, T_g_K=None, T_initial_K=298.15,
                    eps=EPS_FAI_DEFAULT, fraction=0.95):
    """Lumped heat-up time with h = h_gas(d, P, T_g) + linearised h_rad.
    Compare with the vacuum (radiation-only) value to see how much the gas
    accelerates the cold-particle heat-up at each operating pressure."""
    if T_g_K is None:
        T_g_K = T_w_K
    h = (gas_heat_transfer_coeff(d_um, P_pa, T_g_K)
         + h_rad_linearized(T_w_K, T_initial_K, eps))
    return heatup_time_lumped(d_um, T_w_K, h, T_initial_K, fraction=fraction)


# ---------------------------------------------------------------------------
# Product back-diffusion shell (caveat 5: reversible Path A)
# ---------------------------------------------------------------------------

def product_surface_pressure(T_p_K, P_pa, d_um, dH_kJ=130.0, dS_J_per_K=215.0,
                             alpha=1.0, M_prod=M_HCN, yield_frac=1.0):
    """Upper-bound partial pressure of a decomposition product (HCN/NH3) at the
    particle surface, from quasi-steady diffusion away from a sphere:

        n_dot_prod = yield_frac * J_m / M_FAI        (mol/m^2/s)
        c_s        = n_dot_prod * r / D_prod          (mol/m^3)
        P_s        = c_s R T

    D_prod is approximated by scaling the FAI-in-N2 Chapman-Enskog coefficient
    by sqrt(mu_FAI/mu_prod) (lighter product -> faster diffusion); using
    yield_frac = 1 (ALL evaporating FAI converted to product) makes this a hard
    upper bound. If even this bound is far below P_eq, the reverse
    recombination (HCN + NH3 -> formamidine) cannot throttle decomposition."""
    J = evaporation_flux(T_p_K, P_pa, d_um, dH_kJ, dS_J_per_K, alpha)
    r = (np.asarray(d_um, dtype=float) * 1e-6) / 2.0
    mu_fai = M_FAI * M_N2 / (M_FAI + M_N2)
    mu_prod = M_prod * M_N2 / (M_prod + M_N2)
    D_prod = diffusion_coeff_FAI_in_N2(T_p_K, P_pa) * np.sqrt(mu_fai / mu_prod)
    n_dot = yield_frac * J / M_FAI
    c_s = n_dot * r / D_prod
    return c_s * R * T_p_K


# ---------------------------------------------------------------------------
# v2 coupled ODE with trajectory-integrated decomposition
# ---------------------------------------------------------------------------

def _rhs_gas_v2(t, y, T_w, T_g, P_pa, dH_kJ, dS, alpha, rho, cp, eps, alpha_T,
                Ea_kJ, A_pre):
    T_p, r, _I = y
    if r <= 1e-9 or T_p <= 1.0:
        return np.array([0.0, 0.0, 0.0])
    d_um = 2.0 * r * 1e6
    J = evaporation_flux(T_p, P_pa, d_um, dH_kJ, dS, alpha)
    h_gas = gas_heat_transfer_coeff(d_um, P_pa, T_g, alpha_T)
    q_rad = SIGMA_SB * eps * (T_w**4 - T_p**4)
    q_gas = h_gas * (T_g - T_p)
    q_evap = J * dH_kJ * 1000.0 / M_FAI
    dT_dt = (q_rad + q_gas - q_evap) * 3.0 / (rho * r * cp)
    dr_dt = -J / rho
    dI_dt = A_pre * np.exp(-Ea_kJ * 1000.0 / (R * T_p))
    return np.array([dT_dt, dr_dt, dI_dt])


def simulate_particle_gas_v2(d_um, T_w_K, P_pa, T_g_K=None, dH_kJ=130.0,
                             dS_J_per_K=215.0, alpha=1.0, T_initial_K=None,
                             rho=RHO_FAI, cp=CP_FAI_DEFAULT, eps=EPS_FAI_DEFAULT,
                             alpha_T=ALPHA_T_DEFAULT, Ea_kJ=EA_DECOMP_DRY_KJ,
                             t_max=300.0, fraction_remaining=0.05):
    """simulate_particle_gas + a third ODE state I = ∫ k(T_p(t)) dt, so the
    decomposition fraction is accumulated along the *actual* particle
    temperature trajectory in the gas rather than evaluated at one assumed T.

    Returns t, T_p, r, m_frac, t_95, f_traj.
    """
    if T_g_K is None:
        T_g_K = T_w_K
    if T_initial_K is None:
        T_initial_K = T_g_K
    r0 = (d_um * 1e-6) / 2.0
    A_pre = _decomp_A_pre(Ea_kJ)
    r_target = r0 * fraction_remaining ** (1.0 / 3.0)

    def stop_evap(_t, y, *_a):
        return y[1] - r_target
    stop_evap.terminal = True
    stop_evap.direction = -1

    sol = solve_ivp(
        _rhs_gas_v2, [0, t_max], [T_initial_K, r0, 0.0],
        args=(T_w_K, T_g_K, P_pa, dH_kJ, dS_J_per_K, alpha, rho, cp, eps,
              alpha_T, Ea_kJ, A_pre),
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


# ---------------------------------------------------------------------------
# v3: wall-collision / wall-contact heating (CFD-grounded manifold update)
#
# The momentum analysis (Stk >> 1) says particles cannot follow the gas around
# the manifold bends and settle onto the channel floor within ~50 ms — so they
# spend much of their transit in *contact* with the 260 C walls. Wall contact
# adds a conduction channel  duty * h_c * (T_w - T_p)  on top of gas + radiation,
# where h_c is the effective sphere-averaged contact coefficient (genuinely
# uncertain for a point-contact sphere in low-pressure gas: ~1e2-1e4 W/m2/K
# spanning bounce-only to continuous sliding with a near-wall gas gap) and
# duty in [0,1] is the fraction of time in contact.
# ---------------------------------------------------------------------------

def _rhs_wall(t, y, T_w, T_g, P_pa, dH_kJ, dS, alpha, rho, cp, eps, alpha_T,
              h_c, duty, Ea_kJ, A_pre):
    T_p, r, _I = y
    if r <= 1e-9 or T_p <= 1.0:
        return np.array([0.0, 0.0, 0.0])
    d_um = 2.0 * r * 1e6
    J = evaporation_flux(T_p, P_pa, d_um, dH_kJ, dS, alpha)
    h_gas = gas_heat_transfer_coeff(d_um, P_pa, T_g, alpha_T)
    q_rad = SIGMA_SB * eps * (T_w**4 - T_p**4)
    q_gas = h_gas * (T_g - T_p)
    q_wall = duty * h_c * (T_w - T_p)
    q_evap = J * dH_kJ * 1000.0 / M_FAI
    dT_dt = (q_rad + q_gas + q_wall - q_evap) * 3.0 / (rho * r * cp)
    dr_dt = -J / rho
    dI_dt = A_pre * np.exp(-Ea_kJ * 1000.0 / (R * T_p))
    return np.array([dT_dt, dr_dt, dI_dt])


def simulate_particle_wall(d_um, T_w_K, P_pa, h_contact, duty=1.0, T_g_K=None,
                           dH_kJ=130.0, dS_J_per_K=215.0, alpha=1.0,
                           T_initial_K=None, rho=RHO_FAI, cp=CP_FAI_DEFAULT,
                           eps=EPS_FAI_DEFAULT, alpha_T=ALPHA_T_DEFAULT,
                           Ea_kJ=EA_DECOMP_DRY_KJ, t_max=300.0,
                           fraction_remaining=0.05):
    """simulate_particle_gas_v2 + a duty-cycled wall-contact conduction term.

    h_contact : effective sphere-averaged wall-contact coefficient (W/m2/K)
    duty      : fraction of the transit spent in wall contact (0 = free flight)

    Returns t, T_p, r, m_frac, t_95, f_traj.
    """
    if T_g_K is None:
        T_g_K = T_w_K
    if T_initial_K is None:
        T_initial_K = T_g_K
    r0 = (d_um * 1e-6) / 2.0
    A_pre = _decomp_A_pre(Ea_kJ)
    r_target = r0 * fraction_remaining ** (1.0 / 3.0)

    def stop_evap(_t, y, *_a):
        return y[1] - r_target
    stop_evap.terminal = True
    stop_evap.direction = -1

    sol = solve_ivp(
        _rhs_wall, [0, t_max], [T_initial_K, r0, 0.0],
        args=(T_w_K, T_g_K, P_pa, dH_kJ, dS_J_per_K, alpha, rho, cp, eps,
              alpha_T, h_contact, duty, Ea_kJ, A_pre),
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


def steady_state_T_wall(d_um, T_w_K, P_pa, h_contact, duty=1.0, T_g_K=None,
                        dH_kJ=130.0, dS_J_per_K=215.0, alpha=1.0,
                        eps=EPS_FAI_DEFAULT, alpha_T=ALPHA_T_DEFAULT):
    """Particle temperature where radiation + gas + wall contact = evaporation."""
    if T_g_K is None:
        T_g_K = T_w_K

    def imbalance(T_p):
        J = evaporation_flux(T_p, P_pa, d_um, dH_kJ, dS_J_per_K, alpha)
        q = (SIGMA_SB * eps * (T_w_K**4 - T_p**4)
             + gas_heat_transfer_coeff(d_um, P_pa, T_g_K, alpha_T) * (T_g_K - T_p)
             + duty * h_contact * (T_w_K - T_p))
        return q - J * dH_kJ * 1000.0 / M_FAI

    try:
        return brentq(imbalance, 200.0, T_w_K - 0.01, maxiter=200, xtol=1e-3)
    except ValueError:
        return float("nan")


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    T_w = 533.15  # 260 C, gas and walls
    print("=== Knudsen map, 200 um particle, N2 at 260 C ===")
    for name, P in P_OPERATING_PA.items():
        lam = mean_free_path(P, T_w)
        Kn = knudsen_number(200, P, T_w)
        regime = ("continuum" if Kn < 0.1 else
                  "transition" if Kn < 10 else "free molecular")
        print(f"  {name:>11} = {P:10.3e} Pa  lambda = {lam*1e6:10.2f} um  "
              f"Kn = {Kn:9.3f}  ({regime})")

    print("\n=== Gas heat-transfer coeff & steady-state T_p, 200 um, eps=0.5 ===")
    for name, P in P_OPERATING_PA.items():
        h = gas_heat_transfer_coeff(200, P, T_w)
        Tss = steady_state_T_gas(200, T_w, P, eps=0.5)
        _, _, _, _, t95 = simulate_particle_gas(200, T_w, P, eps=0.5)
        print(f"  {name:>11}: h_gas = {h:9.3f} W/m2/K   "
              f"T_p,ss = {Tss-273.15:6.1f} C   t_95 = {t95:8.2f} s")

    print("\n=== Reference (vacuum, from fai_kinetics_extended) ===")
    print("  pure vacuum: T_p,ss ~ 141 C, t_95 ~ 88 s   (Tomas isothermal: 20 ms)")

    print("\n=== v2: momentum coupling, 200 um in the 6x13 mm channel (u~30 m/s, L=0.1 m) ===")
    for name, P in P_OPERATING_PA.items():
        Cc = cunningham_slip(200, P, T_w)
        tau_p = particle_response_time(200, P, T_w)
        v_set = settling_velocity(200, P, T_w)
        Stk = stokes_number(200, P, T_w, 30.0, 0.1)
        print(f"  {name:>11}: Cc = {Cc:10.1f}  tau_p = {tau_p:8.2f} s  "
              f"v_settle = {v_set:9.2f} m/s  Stk = {Stk:10.1f}")

    print("\n=== v2: heat-up time (cold 100 um particle), gas + radiation ===")
    for name, P in P_OPERATING_PA.items():
        t_h = heatup_time_gas(100, P, T_w)
        print(f"  {name:>11}: t_95%dT = {t_h:8.3f} s")

    print("\n=== v2: product back-pressure bound at the surface (200 um, 260 C) ===")
    P_eq = vapor_pressure_Pa(T_w, 130.0, 215.0)
    for name, P in P_OPERATING_PA.items():
        Ps = product_surface_pressure(T_w, P, 200)
        print(f"  {name:>11}: P_s(HCN bound) = {Ps:10.3e} Pa  "
              f"(P_eq,FAI = {P_eq:.0f} Pa, ratio {Ps/P_eq:.2e})")

    print("\n=== v2: trajectory-coupled decomposition, 200 um, eps=0.5 ===")
    for name, P in P_OPERATING_PA.items():
        _, _, _, _, t95, f_tr = simulate_particle_gas_v2(200, T_w, P, eps=0.5)
        print(f"  {name:>11}: t_95 = {t95:8.2f} s   f_traj = {f_tr:.3e}")

    print("\n=== v3: wall contact, 200 um at the CFD pressure (0.6 torr) ===")
    P_cfd = 0.6 * TORR_TO_PA
    _, _, _, _, t95_free, _ = simulate_particle_wall(200, T_w, P_cfd, 0.0, duty=0.0, eps=0.5)
    print(f"  free flight                 : t_95 = {t95_free:8.2f} s")
    for h_c in (100.0, 500.0, 2000.0, 10000.0):
        _, _, _, _, t95, _ = simulate_particle_wall(200, T_w, P_cfd, h_c, duty=1.0, eps=0.5)
        Tss = steady_state_T_wall(200, T_w, P_cfd, h_c)
        print(f"  h_c = {h_c:7.0f} W/m2/K (duty 1): t_95 = {t95:8.2f} s "
              f"({t95_free/t95:5.1f}x faster)  T_p,ss = {Tss-273.15:5.1f} C")
