"""Core APGI equations — SSOT v1.2 minimal core.

Authority: APGI Single Source of Truth v1.2 (SSOT) §5–§10, registry
apgi-lean specification 0.7.0. Every function names the registered equation
ID it implements; the float64 reference realisation is
``apgi-lean/verification/python/apgi_ref.py`` and the golden vectors in
``fixtures/ssot-v1.2/golden-vectors.json`` are checked against this module.

Minimal core (SSOT §2.2):

    EQ-ERR-1        ε = x − x̂
    EQ-STD-1        z = (ε − μ_ref)/(σ_ref + ε_stab)      reference excludes ε_t
    EQ-EMA-1/2      two-step EMA; α_EMA = 1 − exp(−dt/T_window)
    EQ-PREC-2       Π = clip(1/(Σ + ε_stab), Π_min, Π_max)
    EQ-PREC-REL-1   Π_rel = Π_eff/Π̄
    EQ-EXCESS-1     |z|_ex = |z| − m₀,  m₀ = √(2/π)
    EQ-DRIVE-1      S_inst = Πᵉ_rel·|zᵉ|_ex + Πⁱ_rel·|zⁱ_eff|_ex     (signed)
    EQ-LEAK-1       S ← (1 − λ)S + λ·S_inst,  λ = 1 − exp(−dt/τ_S)
    EQ-THEFF-1      θ_eff = θ(1 + γ_NE·g_NE)(1 − κ_up·1[lower]) + r + β_5HT − u
    EQ-IGN-2        Bₜ = σ(γ_sig[Sₜ − θ_eff])                      propensity
    EQ-HAZARD-1     P(B(t) = 1) = 1 − exp(−r_max·Bₜ·dt)            dt-invariant
    EQ-IGN-1        Access = 1[S > θ_eff]                            strict
    EQ-ALLO-1       θ′ = θ + η_θ(C − V) + δ_reset·B;  θ ← max(θ_floor, θ₀ + (θ′ − θ₀)e^{−dt/τ_θ})
    EQ-RESET-1      on B = 1: S ← ρ_retain·S                         exactly once
    EQ-REF-1        r ← r·e^{−dt/τ_ref} + δ_ref·B                    extension, off by default

``core_step`` executes the canonical 15-step pipeline of SSOT §10 in its
registered order. The v1.1 forms (uncentered drive, per-step Bernoulli
sampling, Euler target-form threshold, trial-step timescales) live only in
:mod:`apgi.legacy_v11` for reproducing published v1.0/v1.1 results.

Units: time in seconds; model variables in arbitrary units (AU), SSOT §5.1.
Fitted quantities carry placeholders so the loop runs; they are not adopted
values (SSOT §6).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import numpy as np

# ---------------------------------------------------------------------------
# Formulation declaration (APGI-VAL-SPEC-1.2 SCI-002; SSOT §11.1 CFG-CORE)
# ---------------------------------------------------------------------------
MODEL_FORMULATION: dict = {
    "variant_id": "MV-CORE-SSOT-1",
    "configuration": "CFG-CORE",
    "authority": "APGI SSOT v1.2 §5-§10; apgi-lean specification 0.7.0",
    "formulation": "discrete_update",
    "equations": [
        "EQ-ERR-1", "EQ-STD-1", "EQ-EMA-1", "EQ-EMA-2", "EQ-PREC-2", "EQ-PREC-REL-1",
        "EQ-NE-1", "EQ-PREC-ACH-1", "EQ-PREC-SM-1", "EQ-DA-1", "EQ-EXCESS-1",
        "EQ-DRIVE-1", "EQ-THEFF-1", "EQ-IGN-2", "EQ-HAZARD-1", "EQ-COST-1",
        "EQ-VAL-1", "EQ-ALLO-1", "EQ-REF-1", "EQ-RESET-1", "EQ-LEAK-1", "EQ-PRED-1",
    ],
    "pipeline": "SSOT §10, 15 steps; ignition decided on the existing S before accumulation",
    "integration_method": "exact exponential relaxation (EQ-LEAK-1, EQ-ALLO-1, EQ-REF-1)",
    "step_size": {"default": 0.01, "unit": "s", "rule": "EQ-STEP-1: dt <= min(tau)/10"},
    "sampling": "hazard (EQ-HAZARD-1); trial-window sampling must be declared per protocol",
    "threshold": "dynamic allostatic state theta_t (EQ-ALLO-1); theta_eff is read-out only",
    "ignition_boundary": "strict S > theta_eff (EQ-IGN-1); B_t = 0.5 at equality (EQ-IGN-2)",
    "channels": "additive (R3 default); EQ-NORM-1 is a declared extension",
}

# ---------------------------------------------------------------------------
# Canonical constants and defaults (SSOT §6)
# ---------------------------------------------------------------------------
DT_DEFAULT: float = 0.01  # s, dt₀ (§6.1)
EPS_STAB: float = 1e-8  # ε_stab (§6.1)
M0: float = math.sqrt(2.0 / math.pi)  # m₀ = E|z|, z ~ N(0, 1) (EQ-EXCESS-1)
T_WINDOW_E: float = 5.0  # s, exteroceptive reference window
T_WINDOW_I: float = 10.0  # s, interoceptive reference window

PI_MIN: float = 0.1  # AU, precision clamp (§6.1)
PI_MAX: float = 10.0  # AU

TAU_S_DEFAULT: float = 0.3  # s, τ_S ∈ [0.2, 0.5]
THETA_0_DEFAULT: float = 0.35  # AU, θ₀ ∈ [0.25, 0.85] (series default)
THETA_BAND: tuple[float, float] = (0.25, 0.85)  # regime labels, not invariants
THETA_FLOOR: float = 0.0  # AU, θ_floor
TAU_THETA_DEFAULT: float = 20.0  # s, τ_θ ∈ [10, 30]
ETA_THETA_DEFAULT: float = 0.0  # fitted; 0 removes the allostatic drive
DELTA_RESET_DEFAULT: float = 0.0  # fitted, ≥ 0
RHO_RETAIN_DEFAULT: float = 0.3  # fitted; canonical [0.1, 0.5]
GAMMA_SIG_DEFAULT: float = 5.0  # AU⁻¹, fitted; waking band [2, 7.5] (placeholder)
R_MAX_DEFAULT: float = 1.0  # s⁻¹, placeholder; design value 10 only at OP-V12 (B-13)
BETA_SM_DEFAULT: float = 0.6  # fitted; [0.1, 1.2], waking [0.3, 0.8] (placeholder)

G_ACH_DEFAULT: float = 1.0
G_NE_DEFAULT: float = 1.0
GAMMA_NE_DEFAULT: float = 0.0  # no default sign (R6); prior symmetric about 0
NE_SUBDOMINANCE_LIMIT: float = 0.5  # max |γ_NE|·g_NE (EQ-NE-1)
BETA_DA_DEFAULT: float = 0.0
BETA_5HT_DEFAULT: float = 0.0

TAU_REF_DEFAULT: float = 0.3  # s, τ_ref ∈ [0.2, 0.5]
DELTA_REF_DEFAULT: float = 0.0  # AU; off by default (EQ-REF-1 extension)

#: B-13 / SSOT §9.3: the declared v1.2 design operating point. Every simulation
#: reported as a model prediction runs here or at a fitted point; r_max = 10 s⁻¹
#: is a design value until fitted. The series default θ₀ = 0.35 is unchanged.
OP_V12: dict = {"gamma_sig": 7.5, "theta0": 0.62, "r_max": 10.0}

#: CFG-CORE parameter set used by :func:`core_step` (same keys and values as
#: apgi-lean ``apgi_ref.CORE_DEFAULTS``).
CORE_DEFAULTS: dict = dict(
    dt=DT_DEFAULT, tau_S=TAU_S_DEFAULT, theta0=THETA_0_DEFAULT, tau_theta=TAU_THETA_DEFAULT,
    theta_floor=THETA_FLOOR, eta_theta=ETA_THETA_DEFAULT, delta_reset=DELTA_RESET_DEFAULT,
    rho_retain=RHO_RETAIN_DEFAULT, gamma_sig=GAMMA_SIG_DEFAULT, r_max=R_MAX_DEFAULT,
    c1=0.0, c2=0.0, v1=0.0, v2=0.0, g_ach=G_ACH_DEFAULT, g_ne=G_NE_DEFAULT,
    gamma_ne=GAMMA_NE_DEFAULT, beta_da=BETA_DA_DEFAULT, beta_5ht=BETA_5HT_DEFAULT,
    kappa_up=0.0, u_urg=0.0, tau_ref=TAU_REF_DEFAULT, delta_ref=DELTA_REF_DEFAULT,
    pi_min=PI_MIN, pi_max=PI_MAX, pi_bar_e=1.0, pi_bar_i=1.0,
    eta_pred_e=0.0, eta_pred_i=0.0, T_e=T_WINDOW_E, T_i=T_WINDOW_I, eps_stab=EPS_STAB,
)


# ---------------------------------------------------------------------------
# Input validation (TC-13: NaN/Inf rejected, no silent propagation)
# ---------------------------------------------------------------------------
class NonFiniteInputError(ValueError):
    """TC-13: a caller-supplied input is NaN, infinite or not a real number."""


class NonFiniteStateError(OverflowError):
    """TC-13: a step would leave a non-finite state from finite inputs."""


def _finite(name: str, value: float) -> float:
    """Return *value* as float, rejecting NaN/±inf and non-numbers."""
    if isinstance(value, bool) or not isinstance(value, (int, float, np.floating, np.integer)):
        raise NonFiniteInputError(f"{name} must be a real number, got {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise NonFiniteInputError(f"{name} must be finite, got {value!r}")
    return number


def _non_negative(name: str, value: float) -> float:
    number = _finite(name, value)
    if number < 0:
        raise ValueError(f"{name} must be non-negative, got {value!r}")
    return number


#: CFG-CORE parameters that must be strictly positive: timescales, the sigmoid
#: steepness, the hazard rate, the precision normalizers and clamp, the
#: numerical stabilizer (SSOT §6.1).
_POSITIVE_PARAMS = ("dt", "tau_S", "tau_theta", "tau_ref", "gamma_sig", "r_max",
                    "pi_bar_e", "pi_bar_i", "pi_min", "pi_max", "T_e", "T_i", "eps_stab")
#: Sign constraints of SSOT §6 (η_θ, δ_reset, δ_ref, cost and value weights, gains, urgency).
_NON_NEGATIVE_PARAMS = ("eta_theta", "delta_reset", "delta_ref", "c1", "c2", "v1", "v2",
                        "g_ach", "g_ne", "u_urg", "eta_pred_e", "eta_pred_i")


def _resolve_params(params: dict | None) -> dict:
    """Merge *params* over :data:`CORE_DEFAULTS` and reject NaN/±inf (TC-13).

    Every numeric CFG-CORE value must be a finite real number, and the
    quantities in ``_POSITIVE_PARAMS`` must be positive, so a non-finite or
    impossible configuration fails before any step runs instead of producing
    results (for example a NaN β_5HT that silently suppresses every ignition).
    """
    p = {**CORE_DEFAULTS, **(params or {})}
    for name in CORE_DEFAULTS:
        p[name] = _finite(f"params[{name!r}]", p[name])
    for name in _POSITIVE_PARAMS:
        if not p[name] > 0:
            raise ValueError(f"params[{name!r}] must be positive, got {p[name]!r}")
    if p["pi_min"] > p["pi_max"]:
        raise ValueError("params['pi_min'] must not exceed params['pi_max']")
    if p["theta_floor"] != THETA_FLOOR:
        # SSOT §8.2: θ_floor = 0. §10.1 prohibits clipping θ to a floor above 0; a study that
        # declares another floor is a separate model variant, not CFG-CORE.
        raise ValueError(f"params['theta_floor'] must be {THETA_FLOOR} in CFG-CORE (SSOT §8.2, §10.1), "
                         f"got {p['theta_floor']!r}")
    if not p["theta0"] > p["theta_floor"]:
        raise ValueError(f"params['theta0'] must exceed theta_floor, got {p['theta0']!r}")
    for name in _NON_NEGATIVE_PARAMS:
        if p[name] < 0:
            raise ValueError(f"params[{name!r}] must be non-negative, got {p[name]!r}")
    for name in ("rho_retain", "kappa_up"):
        if not 0.0 <= p[name] <= 1.0:
            raise ValueError(f"params[{name!r}] must lie in [0, 1], got {p[name]!r}")
    for ch in ("e", "i"):
        if not p[f"eta_pred_{ch}"] * p["pi_max"] < 2.0:
            raise ValueError(f"EQ-PRED-1 violated: eta_pred_{ch}·pi_max must be < 2")
    return p


def _positive(name: str, value: float) -> float:
    number = _finite(name, value)
    if number <= 0:
        raise ValueError(f"{name} must be positive, got {value!r}")
    return number


def _unit_interval(name: str, value: float) -> float:
    number = _finite(name, value)
    if not 0.0 <= number <= 1.0:
        raise ValueError(f"{name} must lie in [0, 1], got {value!r}")
    return number


# ---------------------------------------------------------------------------
# §7.1–7.3  Prediction errors, standardization, precision
# ---------------------------------------------------------------------------
def prediction_error(x: float, x_hat: float) -> float:
    """EQ-ERR-1: signed prediction error ε = x − x̂."""
    return _finite("x", x) - _finite("x_hat", x_hat)


def prediction_update(x_hat: float, eta_pred: float, pi: float, eps: float) -> float:
    """EQ-PRED-1: x̂ ← x̂ + η_pred·Π·ε (stable while η_pred·Π_max < 2)."""
    return _finite("x_hat", x_hat) + _non_negative("eta_pred", eta_pred) * _non_negative("pi", pi) * _finite("eps", eps)


def standardize(eps: float, mu_ref: float, sigma_ref: float, eps_stab: float = EPS_STAB) -> float:
    """EQ-STD-1: z = (ε − μ_ref)/(σ_ref + ε_stab).

    The reference statistics MUST exclude the current sample and MUST come
    from an estimator separate from the precision variance (SSOT §7.2).
    """
    return (_finite("eps", eps) - _finite("mu_ref", mu_ref)) / (
        _non_negative("sigma_ref", sigma_ref) + _positive("eps_stab", eps_stab)
    )


def ema_alpha(dt: float, window: float) -> float:
    """EQ-EMA-2: α_EMA = 1 − exp(−dt/T_window) ∈ (0, 1)."""
    return -math.expm1(-(_positive("dt", dt) / _positive("window", window)))


def ema_update(mu: float, sigma2: float, eps: float, alpha_ema: float) -> tuple[float, float]:
    """EQ-EMA-1/2 two-step EMA: the variance residual uses the mean BEFORE ε enters it."""
    mu, sigma2, eps = _finite("mu", mu), _non_negative("sigma2", sigma2), _finite("eps", eps)
    a = _unit_interval("alpha_ema", alpha_ema)
    return (1.0 - a) * mu + a * eps, (1.0 - a) * sigma2 + a * (eps - mu) ** 2


def prec_clamp(x: float, lo: float = PI_MIN, hi: float = PI_MAX) -> float:
    """Hard precision clamp [Π_min, Π_max], applied after every modulation step."""
    return max(_finite("lo", lo), min(_finite("hi", hi), _finite("precision", x)))


def precision_from_variance(sigma2: float, eps_stab: float = EPS_STAB,
                            lo: float = PI_MIN, hi: float = PI_MAX) -> float:
    """EQ-PREC-2: Π_raw = 1/(Σ + ε_stab), Π = clip(Π_raw, Π_min, Π_max)."""
    return prec_clamp(1.0 / (_non_negative("sigma2", sigma2) + _positive("eps_stab", eps_stab)), lo, hi)


def prec_rel(pi_eff: float, pi_bar: float) -> float:
    """EQ-PREC-REL-1: Π_rel = Π_eff/Π̄ (normalization follows clamping; not re-clamped)."""
    return _non_negative("pi_eff", pi_eff) / _positive("pi_bar", pi_bar)


# ---------------------------------------------------------------------------
# §7.4  Neuromodulatory gains and somatic marker
# ---------------------------------------------------------------------------
def ne_clamp(gamma_NE: float, g_NE: float, bound: float = NE_SUBDOMINANCE_LIMIT) -> float:
    """EQ-NE-1: g_NE ← bound/|γ_NE| when |γ_NE|·g_NE > bound (either sign of γ_NE).

    Applied once per step before either NE pathway reads g_NE.
    """
    gamma_NE, g_NE = _finite("gamma_NE", gamma_NE), _non_negative("g_NE", g_NE)
    bound = _non_negative("bound", bound)
    return g_NE if abs(gamma_NE) * g_NE <= bound else bound / abs(gamma_NE)


def ne_factor(gamma_NE: float, g_NE: float, bound: float = NE_SUBDOMINANCE_LIMIT) -> float:
    """EQ-NE-1: the θ_eff factor 1 + γ_NE·g_NE after the clamp, always in [0.5, 1.5]."""
    return 1.0 + _finite("gamma_NE", gamma_NE) * ne_clamp(gamma_NE, g_NE, bound)


def compute_pi_e_eff(pi_e: float, g_ACh: float = G_ACH_DEFAULT,
                     lo: float = PI_MIN, hi: float = PI_MAX) -> float:
    """EQ-PREC-ACH-1: Πᵉ_eff = clip(g_ACh·Πᵉ, Π_min, Π_max)."""
    return prec_clamp(_non_negative("g_ACh", g_ACh) * _non_negative("pi_e", pi_e), lo, hi)


def compute_pi_i_eff(pi_i_baseline: float, beta_sm: float, M_hat: float,
                     g_NE: float = G_NE_DEFAULT, lo: float = PI_MIN, hi: float = PI_MAX) -> float:
    """EQ-PREC-SM-1: Πⁱ_eff = clip(g_NE·Πⁱ_baseline·exp(β_SM·M̂(c,a)), Π_min, Π_max).

    ``g_NE`` must already be the EQ-NE-1-clamped gain when γ_NE ≠ 0. With
    β_SM = 1.2 and M̂ = +2 the gain factor is ≈ 11, so the Π_max clamp binds
    over much of the range (SSOT §7.4); report the clamped fraction.
    """
    pi_i_baseline = _non_negative("pi_i_baseline", pi_i_baseline)
    beta_sm, M_hat = _finite("beta_sm", beta_sm), _finite("M_hat", M_hat)
    return prec_clamp(_non_negative("g_NE", g_NE) * pi_i_baseline * math.exp(beta_sm * M_hat), lo, hi)


def somatic_marker(gamma_V: float, bold_vmpfc: float, gamma_A: float, scr: float) -> float:
    """EQ-SM-1: M̂(c,a) = clip(γ_V·BOLD_vmPFC + γ_A^M·SCR, −2, +2) (standardized inputs)."""
    m = _finite("gamma_V", gamma_V) * _finite("bold_vmpfc", bold_vmpfc) + _finite("gamma_A", gamma_A) * _finite("scr", scr)
    return max(-2.0, min(2.0, m))


def da_bias(z_i: float, beta_DA: float = BETA_DA_DEFAULT) -> float:
    """EQ-DA-1: zⁱ_eff = zⁱ + β_DA (never a precision multiplier; non-monotonic salience)."""
    return _finite("z_i", z_i) + _finite("beta_DA", beta_DA)


# ---------------------------------------------------------------------------
# §7.5  Instantaneous drive (minimal core)
# ---------------------------------------------------------------------------
def excess(z: float, m0: float = M0) -> float:
    """EQ-EXCESS-1: |z|_ex = |z| − m₀ (stimulus-free mean 0 for standard-normal z)."""
    return abs(_finite("z", z)) - _finite("m0", m0)


def drive(pi_rel_e: float, z_e: float, pi_rel_i: float, z_i_eff: float, m0: float = M0) -> float:
    """EQ-DRIVE-1: S_inst = Πᵉ_rel·|zᵉ|_ex + Πⁱ_rel·|zⁱ_eff|_ex.

    Signed, with stimulus-free mean 0; equal-magnitude errors of opposite sign
    contribute equally. Additive channels (R3 default). The uncentered Π·|z|
    and the rectified excess are prohibited (SSOT §10.1).
    """
    return _non_negative("pi_rel_e", pi_rel_e) * excess(z_e, m0) + _non_negative("pi_rel_i", pi_rel_i) * excess(z_i_eff, m0)


def norm_gains(pi_rel_e: float, pi_rel_i: float) -> tuple[float, float]:
    """EQ-NORM-1 (R3 extension, off by default): budget-2 divisive normalization."""
    pe, pi = _non_negative("pi_rel_e", pi_rel_e), _non_negative("pi_rel_i", pi_rel_i)
    total = pe + pi
    if total <= 0:
        raise ValueError("EQ-NORM-1 needs Πᵉ_rel + Πⁱ_rel > 0")
    return 2.0 * pe / total, 2.0 * pi / total


# ---------------------------------------------------------------------------
# §7.6  Accumulation and step rule
# ---------------------------------------------------------------------------
def leak_gain(dt: float = DT_DEFAULT, tau_S: float = TAU_S_DEFAULT) -> float:
    """EQ-LEAK-1: λ = 1 − exp(−dt/τ_S) ∈ (0, 1) (0.0328 at the defaults)."""
    return -math.expm1(-(_positive("dt", dt) / _positive("tau_S", tau_S)))


def accumulate_S_t(S_prev: float, S_input: float, tau_S: float = TAU_S_DEFAULT,
                   dt: float = DT_DEFAULT) -> float:
    """EQ-LEAK-1: S(t+1) = (1 − λ)·S(t) + λ·S_inst(t), λ = 1 − exp(−dt/τ_S).

    Exact for piecewise-constant input and dt-invariant under constant input.
    ``dt`` and ``tau_S`` are in seconds.
    """
    lam = leak_gain(dt, tau_S)
    return (1.0 - lam) * _finite("S_prev", S_prev) + lam * _finite("S_input", S_input)


def step_rule(dt: float, *taus: float) -> bool:
    """EQ-STEP-1: dt ≤ min(τ_S, τ_θ, τ_Π[, τ_res])/10."""
    if not taus:
        raise ValueError("step_rule needs at least one timescale")
    return _positive("dt", dt) <= min(_positive("tau", t) for t in taus) / 10.0


# ---------------------------------------------------------------------------
# §8  Allostatic threshold dynamics
# ---------------------------------------------------------------------------
def cost(S: float, B_prev: int, c1: float, c2: float, c3: float = 0.0, action: float = 0.0) -> float:
    """EQ-COST-1: C(t) = c₁·S(t) + c₂·B(t−1) [+ c₃‖a_t‖] (signed; c₂ ≥ 0)."""
    return (_finite("c1", c1) * _finite("S", S) + _non_negative("c2", c2) * int(B_prev)
            + _finite("c3", c3) * _non_negative("action", action))


def info_value(z_e: float, z_i_eff: float, v1: float, v2: float) -> float:
    """EQ-VAL-1: V(t) = v₁|zᵉ| + v₂|zⁱ_eff| (v₁, v₂ ≥ 0)."""
    return _non_negative("v1", v1) * abs(_finite("z_e", z_e)) + _non_negative("v2", v2) * abs(_finite("z_i_eff", z_i_eff))


def threshold_step(theta_t: float, C: float, V: float, fired: bool | int,
                   theta_0: float = THETA_0_DEFAULT, eta_theta: float = ETA_THETA_DEFAULT,
                   delta_reset: float = DELTA_RESET_DEFAULT, dt: float = DT_DEFAULT,
                   tau_theta: float = TAU_THETA_DEFAULT, theta_floor: float = THETA_FLOOR) -> float:
    """EQ-ALLO-1, canonical discrete update (SSOT §8.2).

        θ′ = θ + η_θ[C − V] + δ_reset·B(t)
        θ_{t+1} = max(θ_floor, θ₀ + (θ′ − θ₀)·exp(−dt/τ_θ))

    Allostatic step first, exact decay second, floor last. η_θ is the
    discrete rate (η_θ^disc = η_θ^cont·dt). δ_reset is applied here and
    nowhere else (exactly once per event). θ may leave the θ₀ band.
    """
    theta_prime = (_finite("theta_t", theta_t) + _non_negative("eta_theta", eta_theta) * (_finite("C", C) - _finite("V", V))
                   + _non_negative("delta_reset", delta_reset) * int(bool(fired)))
    decayed = _finite("theta_0", theta_0) + (theta_prime - theta_0) * math.exp(-(_positive("dt", dt) / _positive("tau_theta", tau_theta)))
    floor = _finite("theta_floor", theta_floor)
    if floor > THETA_FLOOR:
        raise ValueError("SSOT §10.1: a θ floor above θ_floor = 0 is a prohibited shortcut, got "
                         f"{theta_floor!r}")
    return max(floor, decayed)


def theta_equilibrium(C: float, V: float, theta_0: float = THETA_0_DEFAULT,
                      eta_theta: float = ETA_THETA_DEFAULT, dt: float = DT_DEFAULT,
                      tau_theta: float = TAU_THETA_DEFAULT) -> float:
    """Fixed point of EQ-ALLO-1 between events under constant C, V (floor not binding).

    θ* = θ₀ + g·η_θ(C − V)/(1 − g), g = exp(−dt/τ_θ). In the continuous limit
    this is θ₀ + τ_θ·η_θ^cont·(C − V) (CL-29).
    """
    g = math.exp(-(_positive("dt", dt) / _positive("tau_theta", tau_theta)))
    return _finite("theta_0", theta_0) + g * _non_negative("eta_theta", eta_theta) * (_finite("C", C) - _finite("V", V)) / (1.0 - g)


def theta_eff(theta_t: float, gamma_NE: float = GAMMA_NE_DEFAULT, g_NE: float = G_NE_DEFAULT,
              kappa_up: float = 0.0, lower_ignited: bool = False, r: float = 0.0,
              beta_5HT: float = BETA_5HT_DEFAULT, u: float = 0.0) -> float:
    """EQ-THEFF-1 (read-out only; never written back to θ):

        θ_eff = θ·(1 + γ_NE·g_NE)·(1 − κ_up·1[lower ignited]) + r(t) + β_5HT − u(t)

    g_NE is clamped by EQ-NE-1 inside. NE scales θ; β_5HT shifts it.
    """
    gate = 1.0 - _non_negative("kappa_up", kappa_up) * (1.0 if lower_ignited else 0.0)
    return (_finite("theta_t", theta_t) * ne_factor(gamma_NE, g_NE) * gate
            + _non_negative("r", r) + _finite("beta_5HT", beta_5HT) - _non_negative("u", u))


def apply_ne_threshold_gain(theta_t: float, g_NE: float, gamma_NE: float = GAMMA_NE_DEFAULT) -> float:
    """θ·(1 + γ_NE·g_NE) with the EQ-NE-1 clamp: the NE factor of EQ-THEFF-1.

    A read-out for the ignition comparison only (SSOT §8.5): never assign the
    result back to the threshold state. γ_NE may take either sign (R6).
    """
    return _finite("theta_t", theta_t) * ne_factor(gamma_NE, g_NE)


def urgency(t_ep: float, u_max: float = 0.0, tau_u: float = 1.0) -> float:
    """EQ-URG-1 (R7 extension): u(t) = u_max(1 − exp(−t_ep/τ_u)) ≥ 0; u_max = 0 recovers the core."""
    return _non_negative("u_max", u_max) * -math.expm1(-(_non_negative("t_ep", t_ep) / _positive("tau_u", tau_u)))


# ---------------------------------------------------------------------------
# §9  Ignition, reset and observation
# ---------------------------------------------------------------------------
def ignition_probability(S_t: float, theta_eff_t: float, gamma_sig: float = GAMMA_SIG_DEFAULT) -> float:
    """EQ-IGN-2: ignition propensity Bₜ = σ(γ_sig·[Sₜ − θ_eff,t]) ∈ (0, 1).

    A propensity, NOT a per-step probability: sample events through
    :func:`hazard_probability` (EQ-HAZARD-1). Bₜ = 0.5 at S = θ_eff.
    """
    x = _positive("gamma_sig", gamma_sig) * (_finite("S_t", S_t) - _finite("theta_eff", theta_eff_t))
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


ignition_propensity = ignition_probability


def hazard_probability(B_t: float, r_max: float = R_MAX_DEFAULT, dt: float = DT_DEFAULT) -> float:
    """EQ-HAZARD-1: P(B(t) = 1 | state) = 1 − exp(−r_max·Bₜ·dt).

    dt-invariant: n steps of dt give the survival probability of one step of n·dt.
    """
    return -math.expm1(-(_positive("r_max", r_max) * _unit_interval("B_t", B_t) * _positive("dt", dt)))


def sample_ignition(B_t: float, rng: np.random.Generator, r_max: float = R_MAX_DEFAULT,
                    dt: float = DT_DEFAULT) -> bool:
    """Draw B(t) ~ Bernoulli(1 − exp(−r_max·Bₜ·dt)) (EQ-HAZARD-1)."""
    return bool(rng.random() < hazard_probability(B_t, r_max, dt))


def sample_trial_window(B_t: float, rng: np.random.Generator) -> bool:
    """Trial-window sampling: one draw with probability Bₜ per registered decision window.

    Only for a protocol that declares a trial-level decision window before
    fitting (SSOT §9.1). Never call this once per integration step.
    """
    return bool(rng.random() < _unit_interval("B_t", B_t))


def ignition_decision_strict(S_t: float, theta_eff_t: float) -> bool:
    """EQ-IGN-1 hard-threshold limit: Access = 1[S > θ_eff]; equality is subthreshold."""
    return _finite("S_t", S_t) > _finite("theta_eff", theta_eff_t)


ignites = ignition_decision_strict


def post_ignition_reset(S_t: float, fired: bool | int, rho_retain: float = RHO_RETAIN_DEFAULT) -> float:
    """EQ-RESET-1: on B(t) = 1, S ← ρ_retain·S, exactly once per event."""
    S_t, rho_retain = _finite("S_t", S_t), _unit_interval("rho_retain", rho_retain)
    return rho_retain * S_t if fired else S_t


def refractory_step(r: float, fired: bool | int, dt: float = DT_DEFAULT,
                    tau_ref: float = TAU_REF_DEFAULT, delta_ref: float = DELTA_REF_DEFAULT) -> float:
    """EQ-REF-1 (extension, pipeline step 11): r(t+1) = r(t)·e^{−dt/τ_ref} + δ_ref·B(t)."""
    return (_non_negative("r", r) * math.exp(-(_positive("dt", dt) / _positive("tau_ref", tau_ref)))
            + _non_negative("delta_ref", delta_ref) * int(bool(fired)))


def propensity_floor(gamma_sig: float, theta_eff_t: float) -> float:
    """EQ-FLOOR-1: Bₜ at S = 0, σ(−γ_sig·θ_eff)."""
    return ignition_probability(0.0, theta_eff_t, gamma_sig)


def operating_point(gamma_sig: float, theta0: float, r_max: float) -> dict:
    """R1 / TC-14 report: γ_sig·θ₀, the soft floor σ(−γ_sig·θ₀) and the
    stimulus-free hazard r_max·σ(−γ_sig·θ₀) in s⁻¹, before noise in S."""
    floor = propensity_floor(gamma_sig, theta0)
    return {"gamma_sig_theta0": gamma_sig * theta0, "propensity_floor": floor,
            "baseline_rate": _positive("r_max", r_max) * floor}


def p_hit(propensities: Iterable[float], r_max: float = R_MAX_DEFAULT, dt: float = DT_DEFAULT) -> float:
    """EQ-OBS-1: P(hit) = 1 − exp(−r_max·Σ_{t∈W} Bₜ·dt)."""
    total = sum(_unit_interval("B_t", b) for b in propensities)
    return -math.expm1(-(_positive("r_max", r_max) * total * _positive("dt", dt)))


def p_report(phit: float, g: float, lapse: float) -> float:
    """EQ-OBS-2: P(report) = g + (1 − g − λ_lapse)·P(hit)."""
    phit, g, lapse = _unit_interval("phit", phit), _unit_interval("g", g), _unit_interval("lapse", lapse)
    if g + lapse > 1.0:
        raise ValueError("g + lapse must not exceed 1")
    return g + (1.0 - g - lapse) * phit


# ---------------------------------------------------------------------------
# §10  Canonical computational pipeline
# ---------------------------------------------------------------------------
_STATE_FLOATS = ("S", "theta", "r", "xhat_e", "xhat_i", "mu_e", "s2_e", "mu_i", "s2_i")


def core_params(**overrides: float) -> dict:
    """CFG-CORE parameters with *overrides*; unknown keys are rejected."""
    unknown = set(overrides) - set(CORE_DEFAULTS)
    if unknown:
        raise KeyError(f"unknown CFG-CORE parameters: {sorted(unknown)}")
    return _resolve_params(overrides)


def core_state(params: dict | None = None) -> dict:
    """Initial state: μ(0) = 0, Σ(0) = 1 (EQ-EMA-1/2), θ = θ₀, S = 0, r = 0, empty reference windows."""
    p = _resolve_params(params)
    return dict(S=0.0, theta=float(p["theta0"]), r=0.0, B_prev=0, xhat_e=0.0, xhat_i=0.0,
                mu_e=0.0, s2_e=1.0, mu_i=0.0, s2_i=1.0, ref_e=[], ref_i=[])


def _ref_stats(window: Sequence[float]) -> tuple[float, float]:
    """Sliding-window reference statistics, separate from the precision EMA (EQ-STD-1).
    Before two samples exist the reference is N(0, 1)."""
    if len(window) < 2:
        return 0.0, 1.0
    mu = sum(window) / len(window)
    return mu, math.sqrt(sum((w - mu) ** 2 for w in window) / len(window))


def core_step(state: dict, x_e: float, x_i: float, params: dict | None = None,
              u: float = 1.0) -> tuple[dict, dict]:
    """One timestep of the canonical pipeline (SSOT §10, 15 steps).

    ``u`` is the uniform draw for the hazard sampler (u = 1 never ignites).
    Returns ``(state', log)``. ``state`` is never mutated, so a rejected step
    changes nothing (TC-13). The ignition decision at t uses the existing S,
    which integrates errors up to t − 1 (SSOT §10).
    """
    x_e, x_i, u = _finite("x_e", x_e), _finite("x_i", x_i), _finite("u", u)
    p = _resolve_params(params)
    if not step_rule(p["dt"], p["tau_S"], p["tau_theta"]):
        raise ValueError("EQ-STEP-1 violated: dt must be <= min(tau_S, tau_theta)/10")
    try:
        new, log = _core_step(state, x_e, x_i, p, u)
    except OverflowError as exc:
        raise NonFiniteStateError(f"core_step overflowed: {exc}") from exc
    bad = [k for k in _STATE_FLOATS if not math.isfinite(new[k])]
    bad += [k for k in ("ref_e", "ref_i") if new[k] and not math.isfinite(new[k][-1])]
    if bad:
        raise NonFiniteStateError("core_step would leave a non-finite state: " + ", ".join(bad))
    return new, log


def _core_step(state: dict, x_e: float, x_i: float, p: dict, u: float) -> tuple[dict, dict]:
    s = {**state, "ref_e": list(state["ref_e"]), "ref_i": list(state["ref_i"])}
    eps_s = p["eps_stab"]
    # 2  signed errors with the previous predictions
    eps_e, eps_i = x_e - s["xhat_e"], x_i - s["xhat_i"]
    # 3  standardize against reference statistics that exclude ε_t
    (me, se), (mi, si) = _ref_stats(s["ref_e"]), _ref_stats(s["ref_i"])
    z_e, z_i = (eps_e - me) / (se + eps_s), (eps_i - mi) / (si + eps_s)
    # 4  precision from the separate variance estimate; clamp
    pi_e = max(p["pi_min"], min(p["pi_max"], 1.0 / (s["s2_e"] + eps_s)))
    pi_i = max(p["pi_min"], min(p["pi_max"], 1.0 / (s["s2_i"] + eps_s)))
    # 5  NE clamp, effective precisions, dopamine bias
    g_ne = ne_clamp(p["gamma_ne"], p["g_ne"]) if p["gamma_ne"] else p["g_ne"]
    pi_e_eff = max(p["pi_min"], min(p["pi_max"], p["g_ach"] * pi_e))
    pi_i_eff = max(p["pi_min"], min(p["pi_max"], g_ne * pi_i))
    z_i_eff = z_i + p["beta_da"]
    # 6  drive from relative gains and excess magnitudes
    s_inst = (pi_e_eff / p["pi_bar_e"]) * (abs(z_e) - M0) + (pi_i_eff / p["pi_bar_i"]) * (abs(z_i_eff) - M0)
    # 7  θ_eff (read-out only). Single-level mode: no lower level, so the κ_up gate is 1.
    th_eff = s["theta"] * (1.0 + p["gamma_ne"] * g_ne) + s["r"] + p["beta_5ht"] - p["u_urg"]
    # 8  propensity from the existing S
    b_prop = ignition_probability(s["S"], th_eff, p["gamma_sig"])
    # 9  sample B(t) through the hazard
    B = int(u < -math.expm1(-(p["r_max"] * b_prop * p["dt"])))
    # 10 cost, value, allostatic step with δ_reset·B, exact decay, floor
    C = p["c1"] * s["S"] + p["c2"] * s["B_prev"]
    V = p["v1"] * abs(z_e) + p["v2"] * abs(z_i_eff)
    theta_prime = s["theta"] + p["eta_theta"] * (C - V) + p["delta_reset"] * B
    s["theta"] = max(p["theta_floor"], p["theta0"] + (theta_prime - p["theta0"]) * math.exp(-(p["dt"] / p["tau_theta"])))
    # 11 refractory term (no-op when δ_ref = 0 and r = 0)
    s["r"] = s["r"] * math.exp(-(p["dt"] / p["tau_ref"])) + p["delta_ref"] * B
    # 12 reset, exactly once
    if B:
        s["S"] = p["rho_retain"] * s["S"]
    # 13 accumulate
    lam = -math.expm1(-(p["dt"] / p["tau_S"]))
    s["S"] = (1.0 - lam) * s["S"] + lam * s_inst
    # 14 statistics and predictions
    a_e, a_i = -math.expm1(-(p["dt"] / p["T_e"])), -math.expm1(-(p["dt"] / p["T_i"]))
    s["mu_e"], s["s2_e"] = (1.0 - a_e) * s["mu_e"] + a_e * eps_e, (1.0 - a_e) * s["s2_e"] + a_e * (eps_e - s["mu_e"]) ** 2
    s["mu_i"], s["s2_i"] = (1.0 - a_i) * s["mu_i"] + a_i * eps_i, (1.0 - a_i) * s["s2_i"] + a_i * (eps_i - s["mu_i"]) ** 2
    for key, eps, window in (("ref_e", eps_e, p["T_e"]), ("ref_i", eps_i, p["T_i"])):
        s[key].append(eps)
        del s[key][:-max(2, round(window / p["dt"]))]
    s["xhat_e"] += p["eta_pred_e"] * pi_e * eps_e
    s["xhat_i"] += p["eta_pred_i"] * pi_i * eps_i
    # 15 bookkeeping
    s["B_prev"] = B
    raw = (1.0 / (state["s2_e"] + eps_s), 1.0 / (state["s2_i"] + eps_s), p["g_ach"] * pi_e, g_ne * pi_i)
    clamped = any(not (p["pi_min"] <= x <= p["pi_max"]) for x in raw)
    log = dict(clamp_pi=clamped, clamp_ne=g_ne != p["g_ne"], eps_e=eps_e, eps_i=eps_i, z_e=z_e, z_i=z_i,
               z_i_eff=z_i_eff, pi_e=pi_e, pi_i=pi_i, pi_e_eff=pi_e_eff, pi_i_eff=pi_i_eff, g_ne=g_ne,
               S_inst=s_inst, theta_eff=th_eff, B_prop=b_prop, B=B, C=C, V=V,
               S_decided=state["S"], theta_decided=state["theta"], theta_floor_bound=s["theta"] == p["theta_floor"])
    return s, log


def clamp_report(logs: Sequence[dict]) -> dict:
    """TC-10: fraction of steps on which a precision clamp or the NE clamp engaged."""
    n = len(logs)
    if n == 0:
        return {"steps": 0, "precision_clamped_fraction": 0.0, "ne_clamped_fraction": 0.0,
                "theta_floor_fraction": 0.0}
    return {"steps": n,
            "precision_clamped_fraction": sum(bool(lg["clamp_pi"]) for lg in logs) / n,
            "ne_clamped_fraction": sum(bool(lg["clamp_ne"]) for lg in logs) / n,
            "theta_floor_fraction": sum(bool(lg.get("theta_floor_bound")) for lg in logs) / n}


def run_core(x_e: Iterable[float], x_i: Iterable[float], u: Iterable[float],
             params: dict | None = None) -> tuple[dict, list[dict], dict]:
    """Run the canonical pipeline over input and draw sequences.

    Returns ``(final state, per-step logs, clamp report)``.
    """
    s, logs = core_state(params), []
    for a, b, c in zip(x_e, x_i, u, strict=True):
        s, log = core_step(s, a, b, params, c)
        logs.append(log)
    return s, logs, clamp_report(logs)


def simulate(n_steps: int, params: dict | None = None, seed: int = 0,
             x_e: Sequence[float] | None = None, x_i: Sequence[float] | None = None) -> dict:
    """Seeded run of the canonical pipeline (stimulus-free Gaussian input by default).

    Returns per-step arrays of S, θ_eff, Bₜ and B(t), the clamp report and the
    TC-14 operating-point report, so every run states γ_sig·θ₀, the soft floor
    and the stimulus-free rate (SSOT §9.3).
    """
    if n_steps <= 0:
        raise ValueError("n_steps must be positive")
    rng = np.random.default_rng(seed)
    xe = rng.standard_normal(n_steps) if x_e is None else np.asarray(x_e, dtype=float)
    xi = rng.standard_normal(n_steps) if x_i is None else np.asarray(x_i, dtype=float)
    draws = rng.random(n_steps)
    p = _resolve_params(params)
    _, logs, report = run_core(xe, xi, draws, p)
    B = np.array([lg["B"] for lg in logs], dtype=int)
    return {
        "S": np.array([lg["S_decided"] for lg in logs]),
        "theta_eff": np.array([lg["theta_eff"] for lg in logs]),
        "B_prop": np.array([lg["B_prop"] for lg in logs]),
        "B": B,
        "event_rate": float(B.sum() / (n_steps * p["dt"])),
        "clamp_report": report,
        "operating_point": operating_point(p["gamma_sig"], p["theta0"], p["r_max"]),
        "seed": seed,
    }
