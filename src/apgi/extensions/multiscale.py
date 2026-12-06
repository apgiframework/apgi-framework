"""SSOT v1.2 §12 multiscale and oscillatory architecture (CFG-FULL extension, DEV-0010).

Each function names its equation ID. The equation functions are ports of the apgi-lean reference
twins (``verification/python/apgi_ref.py``, functions ``geo_timescale`` … ``kuramoto_rate``) and
are checked against vectors generated from that module (``fixtures/ssot-v1.2/multiscale-vectors.json``).

    EQ-GEO-1        τ_ℓ = τ₀·k^ℓ (analytic sampling points; τ₀ = 50 ms, k ≈ 133)
    EQ-GRAD-1       log τ(h) = log τ_min + h·log(τ_max/τ_min), h ∈ [0, 1]
    EQ-PSI-1        Ψ(z) = α⁺tanh(γ⁺z) (z ≥ 0), α⁻tanh(γ⁻z) (z < 0); |Ψ|_ex = |Ψ| − m_Ψ
    EQ-MS-1         S_inst,ℓ = Π_rel,ℓ·|Ψ(z_ℓ)|_ex·Γ_ℓ
    EQ-MS-2         S_global = Σ w_ℓ S_inst,ℓ + w_res S_res, w ≥ 0, Σ w + w_res = 1
    EQ-MS-3         S = Σ w_ℓ·Π_ℓ^eff·Γ_ℓ·G_ℓ + w_res·S_res (integrate-then-weight)
    EQ-MS-4         θ₀,ℓ(t) = θ₀,ℓ[1 + κ_down(Π_{ℓ+1}/Π_max)cos φ̄_{ℓ+1}] ∈ [0.5, 1.5]·θ₀,ℓ
    EQ-MS-5         G_ℓ ← e^{−dt/τ_ℓ}G_ℓ + (1 − e^{−dt/τ_ℓ})a_ℓ, a_ℓ = |Ψ(z_ℓ)|_ex (Ψ on), |z_ℓ|_ex (off)
    EQ-RESET-2      on an event G₁ ← ρ_retain·G₁; G_ℓ (ℓ ≥ 2) unchanged
    EQ-PREC-ODE-1   dΠ_ℓ/dt = −Π_ℓ/τ_Π + α_Π|ε_ℓ| + C_down(Π_{ℓ+1} − Π_ℓ) + C_up·ψ(z_{ℓ−1}), clamped
    EQ-PSI-SMALL-1  ψ(z) = tanh(γ_ψ z)
    EQ-LOOP-1       (C_down·τ_Π)(C_up·τ_Π)γ_ψ² < 1 (design heuristic)
    EQ-KUR-1        R = |Σ e^{iφ}|/N, Γ = R²
    EQ-KUR-2        dφ_i/dt = ω_i + (K/N)Σ_j sin(φ_j − φ_i) + Σ_m K_ℓm R_m sin(φ̄_m − φ_i) + ξ

Binding rules carried over from SSOT §12 and §10.1:

* The salience-driven precision ODE (EQ-PREC-ODE-1) and the inverse-variance precision of the
  core (EQ-PREC-2) are never combined in one simulation. :func:`simulate_multiscale` takes either
  fixed level precisions or the ODE, and never reads the core's variance estimator.
* κ_down changes only the relaxation target of θ_ℓ (EQ-MS-4); κ_up enters only θ_eff; neither is
  written back into a threshold state.
* An ignition resets G₁ only (EQ-RESET-2), exactly once per event.
* When Ψ is active the comparison uses the compressed read-out S_c = log(1 + max(S, 0)); the
  integrator state is never overwritten.

Status: Extension (MV-MULTISCALE-EXT-1, exploratory). Level-2 to Level-4 timescales are theoretical
commitments with no direct measurement (SSOT §12.1); nothing here is a fitted or confirmatory result.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from apgi.core import (
    DT_DEFAULT,
    M0,
    PI_MAX,
    PI_MIN,
    THETA_FLOOR,
    _finite,
    _non_negative,
    _positive,
    _unit_interval,
    hazard_probability,
    ignition_probability,
    threshold_step,
)

__all__ = [
    "TAU0_GEO", "K_GEO", "N_LEVELS",
    "geo_timescale", "gradient_timescale", "level_timescales", "tau_pi_for_level",
    "psi", "psi_excess", "psi_small", "prec_ode_rate", "prec_ode_step", "loop_gain",
    "ms_drive", "ms_global", "ms_integrated", "ms_level_input", "ms_level_step",
    "ms_reset_level1", "ms_threshold_target", "compressed_readout",
    "kuramoto_order", "kuramoto_rate", "kuramoto_step", "phase_reset",
    "MultiscaleConfig", "simulate_multiscale",
]

TAU0_GEO: float = 0.05  # s, τ₀ (EQ-GEO-1)
K_GEO: float = 133.0  # geometric ratio retained from v1.1 (EQ-GEO-1)
N_LEVELS: int = 4  # ignition levels ℓ = 1..4; Level 0 is outside the ignition model (§12.1)
TAU_PI_MIN: float = 1.0  # s, design bound τ_Π ≥ 1 s (§12.5)


# ---------------------------------------------------------------------------
# §12.2–12.3 timescales
# ---------------------------------------------------------------------------
def geo_timescale(level: int, tau0: float = TAU0_GEO, k: float = K_GEO) -> float:
    """EQ-GEO-1: τ_ℓ = τ₀·k^ℓ. Analytic sampling points only (R9); not measured values."""
    if isinstance(level, bool) or not isinstance(level, (int, np.integer)) or level < 0:
        raise ValueError(f"level must be a non-negative integer, got {level!r}")
    return _positive("tau0", tau0) * _positive("k", k) ** int(level)


def gradient_timescale(h: float, tau_min: float, tau_max: float) -> float:
    """EQ-GRAD-1: log τ(h) = log τ_min + h·log(τ_max/τ_min), h ∈ [0, 1] (R9).

    τ_min and τ_max are estimated from the participant's own intrinsic-timescale gradient.
    """
    h = _unit_interval("h", h)
    lo, hi = _positive("tau_min", tau_min), _positive("tau_max", tau_max)
    if lo > hi:
        raise ValueError("tau_min must not exceed tau_max")
    return math.exp(math.log(lo) + h * math.log(hi / lo))


def level_timescales(n_levels: int = N_LEVELS, tau0: float = TAU0_GEO, k: float = K_GEO) -> list[float]:
    """τ_ℓ for the ignition levels ℓ = 1..n_levels (EQ-GEO-1)."""
    return [geo_timescale(level, tau0, k) for level in range(1, int(n_levels) + 1)]


def tau_pi_for_level(tau_level: float) -> float:
    """SSOT §12.5: τ_Π = max(1 s, τ_ℓ/10), so dt₀ = 10 ms meets dt ≤ τ_Π/10 at every level."""
    return max(TAU_PI_MIN, _positive("tau_level", tau_level) / 10.0)


# ---------------------------------------------------------------------------
# §12.5 hierarchical precision ODE and loop gain
# ---------------------------------------------------------------------------
def psi_small(z: float, gamma_psi: float) -> float:
    """EQ-PSI-SMALL-1: ψ(z) = tanh(γ_ψ·z) (enters precision only)."""
    return math.tanh(_non_negative("gamma_psi", gamma_psi) * _finite("z", z))


def prec_ode_rate(pi_l: float, eps_l: float, pi_up: float, z_down: float, tau_pi: float,
                  alpha_pi: float, c_down: float, c_up: float, gamma_psi: float) -> float:
    """EQ-PREC-ODE-1: dΠ_ℓ/dt = −Π_ℓ/τ_Π + α_Π|ε_ℓ| + C_down(Π_{ℓ+1} − Π_ℓ) + C_up·ψ(z_{ℓ−1})."""
    pi_l = _finite("pi_l", pi_l)
    return (-pi_l / _positive("tau_pi", tau_pi) + _non_negative("alpha_pi", alpha_pi) * abs(_finite("eps_l", eps_l))
            + _non_negative("c_down", c_down) * (_finite("pi_up", pi_up) - pi_l)
            + _non_negative("c_up", c_up) * psi_small(z_down, gamma_psi))


def prec_ode_step(pi_l: float, eps_l: float, pi_up: float, z_down: float, dt: float, tau_pi: float,
                  alpha_pi: float, c_down: float, c_up: float, gamma_psi: float,
                  pi_min: float = PI_MIN, pi_max: float = PI_MAX) -> float:
    """One forward-Euler step of EQ-PREC-ODE-1, clamped to [Π_min, Π_max] after the step.

    Requires dt ≤ τ_Π/10 (EQ-STEP-1 applied to τ_Π).
    """
    dt, tau_pi = _positive("dt", dt), _positive("tau_pi", tau_pi)
    if dt > tau_pi / 10.0:
        raise ValueError("EQ-STEP-1 violated: dt must be <= tau_pi/10")
    rate = prec_ode_rate(pi_l, eps_l, pi_up, z_down, tau_pi, alpha_pi, c_down, c_up, gamma_psi)
    return min(_positive("pi_max", pi_max), max(_positive("pi_min", pi_min), pi_l + dt * rate))


def loop_gain(c_down: float, c_up: float, tau_pi: float, gamma_psi: float) -> float:
    """EQ-LOOP-1: (C_down·τ_Π)·(C_up·τ_Π)·γ_ψ². Canonical dimensionless form; < 1 is a design heuristic."""
    tau_pi = _positive("tau_pi", tau_pi)
    return ((_non_negative("c_down", c_down) * tau_pi) * (_non_negative("c_up", c_up) * tau_pi)
            * _non_negative("gamma_psi", gamma_psi) ** 2)


# ---------------------------------------------------------------------------
# §12.6 salience, valence transform, aggregation and integration
# ---------------------------------------------------------------------------
def psi(z: float, alpha_plus: float = 1.0, alpha_minus: float = 1.0,
        gamma_plus: float = 1.0, gamma_minus: float = 1.0) -> float:
    """EQ-PSI-1: Ψ(z) = α⁺tanh(γ⁺z) for z ≥ 0, α⁻tanh(γ⁻z) for z < 0. |Ψ(z)| < max(α⁺, α⁻)."""
    z = _finite("z", z)
    if z >= 0:
        return _non_negative("alpha_plus", alpha_plus) * math.tanh(_non_negative("gamma_plus", gamma_plus) * z)
    return _non_negative("alpha_minus", alpha_minus) * math.tanh(_non_negative("gamma_minus", gamma_minus) * z)


def psi_excess(z: float, alpha_plus: float, alpha_minus: float, gamma_plus: float, gamma_minus: float,
               m_psi: float) -> float:
    """|Ψ(z)|_ex = |Ψ(z)| − m_Ψ (EQ-MS-1). m_Ψ is the stimulus-free mean of |Ψ(z)|."""
    return abs(psi(z, alpha_plus, alpha_minus, gamma_plus, gamma_minus)) - _finite("m_psi", m_psi)


def ms_drive(pi_rel: float, psi_ex: float, gamma: float = 1.0) -> float:
    """EQ-MS-1: S_inst,ℓ = Π_rel,ℓ·|Ψ(z_ℓ)|_ex·Γ_ℓ (Γ_ℓ ∈ [0, 1])."""
    return _non_negative("pi_rel", pi_rel) * _finite("psi_ex", psi_ex) * _unit_interval("gamma", gamma)


def _check_weights(weights: Sequence[float], w_res: float) -> list[float]:
    w = [_finite(f"weights[{i}]", x) for i, x in enumerate(weights)]
    w_res = _finite("w_res", w_res)
    if any(x < 0 for x in w) or w_res < 0 or abs(sum(w) + w_res - 1.0) > 1e-9:
        raise ValueError("EQ-MS-2 weights must be non-negative and sum to 1 (with w_res)")
    return w


def ms_global(weights: Sequence[float], drives: Sequence[float], w_res: float = 0.0,
              s_res: float = 0.0) -> float:
    """EQ-MS-2: S_global = Σ w_ℓ S_inst,ℓ + w_res S_res, w_ℓ, w_res ≥ 0, Σ w_ℓ + w_res = 1."""
    w = _check_weights(weights, w_res)
    if len(w) != len(drives):
        raise ValueError("weights and drives must have the same length")
    return sum(a * _finite("drive", d) for a, d in zip(w, drives)) + w_res * _non_negative("s_res", s_res)


def ms_integrated(weights: Sequence[float], prec: Sequence[float], gammas: Sequence[float],
                  G: Sequence[float], w_res: float = 0.0, s_res: float = 0.0) -> float:
    """EQ-MS-3 (integrate-then-weight): S = Σ w_ℓ·Π_ℓ^eff·Γ_ℓ·G_ℓ + w_res·S_res."""
    w = _check_weights(weights, w_res)
    if not len(w) == len(prec) == len(gammas) == len(G):
        raise ValueError("weights, prec, gammas and G must have the same length")
    return (sum(a * _non_negative("prec", p) * _unit_interval("gamma", g) * _finite("G", x)
                for a, p, g, x in zip(w, prec, gammas, G))
            + w_res * _non_negative("s_res", s_res))


def ms_level_input(z: float, psi_on: bool = False, alpha_plus: float = 1.0, alpha_minus: float = 1.0,
                   gamma_plus: float = 1.0, gamma_minus: float = 1.0, m_psi: float = 0.0,
                   m0: float = M0) -> float:
    """EQ-MS-5 level input a_ℓ: |Ψ(z_ℓ)|_ex when Ψ is on, |z_ℓ|_ex when off (F53)."""
    if psi_on:
        return psi_excess(z, alpha_plus, alpha_minus, gamma_plus, gamma_minus, m_psi)
    return abs(_finite("z", z)) - m0


def ms_level_step(dt: float, taus: Sequence[float], G: Sequence[float], a: Sequence[float]) -> list[float]:
    """EQ-MS-5: G_ℓ ← e^{−dt/τ_ℓ}·G_ℓ + (1 − e^{−dt/τ_ℓ})·a_ℓ for every level (exact exponential)."""
    dt = _positive("dt", dt)
    if not len(taus) == len(G) == len(a):
        raise ValueError("taus, G and a must have the same length")
    out = []
    for tau, g, ai in zip(taus, G, a):
        lam = -math.expm1(-(dt / _positive("tau", tau)))
        out.append((1.0 - lam) * _finite("G", g) + lam * _finite("a", ai))
    return out


def ms_reset_level1(G: Sequence[float], rho_retain: float) -> list[float]:
    """EQ-RESET-2: an ignition scales G₁ (index 0) by ρ_retain; G_ℓ for ℓ ≥ 2 is untouched."""
    rho = _unit_interval("rho_retain", rho_retain)
    return [rho * float(g) if i == 0 else float(g) for i, g in enumerate(G)]


def ms_threshold_target(theta0_l: float, kappa_down: float, pi_up: float, pi_max: float,
                        phase_up: float) -> float:
    """EQ-MS-4: θ₀,ℓ(t) = θ₀,ℓ·[1 + κ_down·(Π_{ℓ+1}/Π_max)·cos φ̄_{ℓ+1}], bounded in [0.5, 1.5]·θ₀,ℓ.

    The result is the relaxation target of θ_ℓ, never an assignment to θ_ℓ.
    """
    f = 1.0 + _non_negative("kappa_down", kappa_down) * (_non_negative("pi_up", pi_up) / _positive("pi_max", pi_max)) \
        * math.cos(_finite("phase_up", phase_up))
    return _positive("theta0_l", theta0_l) * max(0.5, min(1.5, f))


def compressed_readout(S: float) -> float:
    """SSOT §12.6: S_c = log(1 + max(S, 0)) when Ψ is active (thresholds on the compressed scale)."""
    return math.log1p(max(_finite("S", S), 0.0))


# ---------------------------------------------------------------------------
# §12.8 oscillatory synchrony gate
# ---------------------------------------------------------------------------
def kuramoto_order(phases: Sequence[float]) -> tuple[float, float]:
    """EQ-KUR-1: R = |Σ exp(iφ)|/N and Γ = R² ∈ [0, 1]. A single phase gives Γ ≡ 1."""
    n = len(phases)
    if n == 0:
        raise ValueError("phases must be non-empty")
    re = sum(math.cos(_finite("phase", p)) for p in phases) / n
    im = sum(math.sin(p) for p in phases) / n
    R = min(1.0, math.hypot(re, im))
    return R, R * R


def _mean_phase(phases: Sequence[float]) -> float:
    return cmath.phase(sum(cmath.exp(1j * p) for p in phases))


def kuramoto_rate(i: int, phases: Sequence[float], omega: float, K: float, xi: float = 0.0,
                  inter: Sequence[tuple[float, float, float]] = ()) -> float:
    """EQ-KUR-2: dφ_i/dt = ω_i + (K/N)Σ_j sin(φ_j − φ_i) + Σ_m K_ℓm R_m sin(φ̄_m − φ_i) + ξ_i.

    ``inter`` holds (K_ℓm, R_m, φ̄_m) for the adjacent levels m = ℓ ± 1.
    """
    n = len(phases)
    own = (_finite("K", K) / n) * sum(math.sin(pj - phases[i]) for pj in phases)
    cross = sum(k * r * math.sin(ph - phases[i]) for k, r, ph in inter)
    return _finite("omega", omega) + own + cross + _finite("xi", xi)


def kuramoto_step(phases: Sequence[float], omegas: Sequence[float], K: float, dt: float,
                  inter: Sequence[tuple[float, float, float]] = (), xi: Sequence[float] | None = None) -> list[float]:
    """One forward-Euler step of EQ-KUR-2 for every oscillator of a level (phases wrapped to (−π, π])."""
    dt = _positive("dt", dt)
    noise = list(xi) if xi is not None else [0.0] * len(phases)
    out = []
    for i, (p, w) in enumerate(zip(phases, omegas)):
        q = p + dt * kuramoto_rate(i, phases, w, K, noise[i], inter)
        out.append(math.atan2(math.sin(q), math.cos(q)))
    return out


def phase_reset(phases: Sequence[float], phi_pref: float = 0.0) -> list[float]:
    """§12.8 post-ignition phase reset: a common rotation Δφ = φ_pref − φ̄_ℓ (R is unchanged)."""
    delta = _finite("phi_pref", phi_pref) - _mean_phase(phases)
    return [math.atan2(math.sin(p + delta), math.cos(p + delta)) for p in phases]


# ---------------------------------------------------------------------------
# Composite multiscale simulation (CFG-FULL extension)
# ---------------------------------------------------------------------------
@dataclass
class MultiscaleConfig:
    """Declared multiscale configuration. Defaults are the SSOT §6.3 initial values, not fits.

    ``precision`` is ``"fixed"`` (Π_ℓ^eff constant, default 1) or ``"ode"`` (EQ-PREC-ODE-1, salience-driven,
    clamped). The core's inverse-variance estimator is never used here (§12.5, §10.1).
    """

    dt: float = DT_DEFAULT
    taus: Sequence[float] = field(default_factory=level_timescales)
    weights: Sequence[float] | None = None  # uniform at init (§6.3)
    w_res: float = 0.0
    theta0: float = 0.62  # OP-V12 design value (B-13)
    gamma_sig: float = 7.5
    r_max: float = 10.0
    rho_retain: float = 0.3
    tau_theta: float = 20.0
    eta_theta: float = 0.0
    delta_reset: float = 0.0
    psi_on: bool = False
    alpha_plus: float = 1.0
    alpha_minus: float = 1.0
    gamma_plus: float = 1.0
    gamma_minus: float = 1.0
    m_psi: float = 0.0
    precision: str = "fixed"
    pi_levels: Sequence[float] | None = None
    alpha_pi: float = 0.0
    c_down: float = 0.0
    c_up: float = 0.0
    gamma_psi: float = 1.0
    pi_min: float = PI_MIN
    pi_max: float = PI_MAX

    def resolved(self) -> dict:
        n = len(self.taus)
        if n < 1:
            raise ValueError("at least one level is required")
        taus = [_positive("tau", t) for t in self.taus]
        dt = _positive("dt", self.dt)
        if dt > min(taus) / 10.0:
            raise ValueError("EQ-STEP-1 violated: dt must be <= min(tau_l)/10")
        weights = list(self.weights) if self.weights is not None else [(1.0 - self.w_res) / n] * n
        if len(weights) != n:
            raise ValueError("weights must have one entry per level")
        _check_weights(weights, self.w_res)
        if self.precision not in ("fixed", "ode"):
            raise ValueError("precision must be 'fixed' or 'ode'")
        pis = list(self.pi_levels) if self.pi_levels is not None else [1.0] * n
        if len(pis) != n:
            raise ValueError("pi_levels must have one entry per level")
        lo, hi = _positive("pi_min", self.pi_min), _positive("pi_max", self.pi_max)
        if lo > hi:
            raise ValueError("pi_min must not exceed pi_max")
        tau_pis = [tau_pi_for_level(t) for t in taus]
        if self.precision == "ode":
            for tp in tau_pis:
                if dt > tp / 10.0:
                    raise ValueError("EQ-STEP-1 violated for the precision ODE: dt must be <= tau_pi/10")
        return dict(n=n, taus=taus, dt=dt, weights=weights, pis=[min(hi, max(lo, _finite("pi", p))) for p in pis],
                    tau_pis=tau_pis, theta0=_positive("theta0", self.theta0),
                    gamma_sig=_positive("gamma_sig", self.gamma_sig), r_max=_positive("r_max", self.r_max),
                    rho=_unit_interval("rho_retain", self.rho_retain), lo=lo, hi=hi)


def simulate_multiscale(z_levels: np.ndarray, u: np.ndarray, config: MultiscaleConfig | None = None,
                        gammas: np.ndarray | None = None, s_res: np.ndarray | None = None) -> dict:
    """Run the SSOT §12 multiscale model on standardized level errors.

    ``z_levels`` has shape (T, L): z_ℓ(t) for the ignition levels. ``u`` (shape (T,)) holds the uniform
    draws of the hazard sampler. ``gammas`` (T, L) supplies Γ_ℓ(t) (default 1, gate off); ``s_res`` (T,)
    supplies the reservoir read-out S_res(t) (default 0).

    Order per step (SSOT §10 adapted to multi-scale mode, as apgi-lean ``ms_event_rate``):
    S from the held G (EQ-MS-3) → B_t on S (or S_c when Ψ is on; EQ-IGN-2) → hazard sample (EQ-HAZARD-1)
    → θ update (EQ-ALLO-1, C = V = 0 unless η_θ is used through δ_reset) → G₁ reset on an event
    (EQ-RESET-2) → level integration (EQ-MS-5) → precision ODE step if declared (EQ-PREC-ODE-1).
    """
    cfg = config or MultiscaleConfig()
    p = cfg.resolved()
    z = np.asarray(z_levels, dtype=float)
    u = np.asarray(u, dtype=float)
    if z.ndim != 2 or z.shape[1] != p["n"]:
        raise ValueError(f"z_levels must have shape (T, {p['n']})")
    T = z.shape[0]
    if u.shape != (T,):
        raise ValueError("u must have shape (T,)")
    if not (np.isfinite(z).all() and np.isfinite(u).all()):
        raise ValueError("z_levels and u must be finite")
    gam = np.ones_like(z) if gammas is None else np.asarray(gammas, dtype=float)
    res = np.zeros(T) if s_res is None else np.asarray(s_res, dtype=float)
    if gam.shape != z.shape or res.shape != (T,):
        raise ValueError("gammas must match z_levels and s_res must have shape (T,)")

    G = [0.0] * p["n"]
    pis = list(p["pis"])
    theta = p["theta0"]
    S_path, theta_path, B_path, Bt_path = np.empty(T), np.empty(T), np.zeros(T, dtype=np.int8), np.empty(T)
    G_path, pi_path = np.empty((T, p["n"])), np.empty((T, p["n"]))
    for t in range(T):
        G_path[t], pi_path[t] = G, pis
        S = ms_integrated(p["weights"], pis, gam[t].tolist(), G, cfg.w_res, float(res[t]))
        read = compressed_readout(S) if cfg.psi_on else S
        b_t = ignition_probability(read, theta, p["gamma_sig"])
        B = int(u[t] < hazard_probability(b_t, p["r_max"], p["dt"]))
        S_path[t], theta_path[t], Bt_path[t], B_path[t] = S, theta, b_t, B
        theta = threshold_step(theta, 0.0, 0.0, B, theta_0=p["theta0"], eta_theta=cfg.eta_theta,
                               delta_reset=cfg.delta_reset, dt=p["dt"], tau_theta=cfg.tau_theta,
                               theta_floor=THETA_FLOOR)
        if B:
            G = ms_reset_level1(G, p["rho"])
        a = [ms_level_input(float(zl), cfg.psi_on, cfg.alpha_plus, cfg.alpha_minus, cfg.gamma_plus,
                            cfg.gamma_minus, cfg.m_psi) for zl in z[t]]
        G = ms_level_step(p["dt"], p["taus"], G, a)
        if cfg.precision == "ode":
            new = []
            for lvl in range(p["n"]):
                pi_up = pis[lvl + 1] if lvl + 1 < p["n"] else pis[lvl]
                z_down = float(z[t, lvl - 1]) if lvl > 0 else 0.0
                new.append(prec_ode_step(pis[lvl], float(z[t, lvl]), pi_up, z_down, p["dt"], p["tau_pis"][lvl],
                                         cfg.alpha_pi, cfg.c_down, cfg.c_up, cfg.gamma_psi, p["lo"], p["hi"]))
            pis = new
    return dict(S=S_path, theta=theta_path, B_t=Bt_path, B=B_path, G=G_path, pi=pi_path,
                events=int(B_path.sum()), variant="MV-MULTISCALE-EXT-1",
                loop_gain=[loop_gain(cfg.c_down, cfg.c_up, tp, cfg.gamma_psi) for tp in p["tau_pis"]]
                if cfg.precision == "ode" else None)
