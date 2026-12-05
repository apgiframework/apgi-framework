"""Synthetic parameter recovery on the SSOT v1.2 core (SSOT §17).

Generates data from the canonical v1.2 dynamics and refits five parameters
by maximum likelihood:

    θ₀      baseline threshold                      AU
    τ_S     surprise accumulation timescale         s
    Πⁱ      baseline interoceptive precision        AU
    β_SM    somatic-marker gain
    γ_sig   sigmoid steepness                       AU⁻¹

Generative model (per step of dt = 10 ms; SSOT §7–§10, single level):

    Πⁱ_eff = clip(Πⁱ·exp(β_SM·M̂), Π_min, Π_max)                     EQ-PREC-SM-1
    S_inst = Πᵉ_rel·(|zᵉ| − m₀) + Πⁱ_rel·(|zⁱ| − m₀)                  EQ-DRIVE-1
    Bₜ     = σ(γ_sig·(Sₜ − θₜ));  B(t) ~ Bernoulli(1 − e^{−r_max·Bₜ·dt})   EQ-IGN-2, EQ-HAZARD-1
    θₜ₊₁   = max(0, θ₀ + (θₜ + η_θ(C − V) − θ₀)·e^{−dt/τ_θ})          EQ-ALLO-1
    S      ← ρ_retain·S on B(t) = 1, then S ← (1 − λ)S + λ·S_inst     EQ-RESET-1, EQ-LEAK-1

Observations: S read with Gaussian noise of known SD, and the every-step
event sequence B(t). Because B is observed, the reset is applied at the
observed events and the likelihood is exact.

Status (SSOT §17): recovery for the registered parameters is NOT yet
established. The OSF HIGH-tier target is Pearson r > 0.85; failure of
recovery is never falsification, and a parameter that fails recovery may not
be retained as freely fitted. Everything below that is not a registered value
(input distributions, r_max = 10 s⁻¹ design value, η_θ, noise SD, ranges) is a
synthetic design choice. The S read-out is an oracle observation; behaviour
carries at most this much information (CL-46).
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize
from scipy.stats import pearsonr

from apgi.core import (
    DT_DEFAULT,
    M0,
    PI_MAX,
    PI_MIN,
    RHO_RETAIN_DEFAULT,
    TAU_THETA_DEFAULT,
    THETA_FLOOR,
)

#: Synthetic design choices (not registered values).
DESIGN: dict = {
    "dt": DT_DEFAULT,
    "r_max": 10.0,  # s⁻¹, OP-V12 design value
    "eta_theta": 2e-5,  # discrete allostatic rate; keeps θ within ≈ 0.05 AU of θ₀
    "tau_theta": TAU_THETA_DEFAULT,
    "rho_retain": RHO_RETAIN_DEFAULT,
    "noise_sd": 0.05,
    "z_e_mean": 1.2,
    "z_i_mean": 0.8,
    "sampling": "hazard",
}

PARAM_NAMES = ("theta_0", "tau_S", "pi_i_baseline", "beta_sm", "gamma_sig")
RECOVERY_TARGET_R = 0.85  # OSF HIGH-tier target (registered target, not yet met)


def _paths(params: NDArray, data: dict, design: dict, B: NDArray | None = None,
           rng: np.random.Generator | None = None) -> tuple[NDArray, NDArray, NDArray, NDArray]:
    """Run the dynamics; sample B when *B* is None, else replay the observed events.

    Returns (S decided, θ decided, propensity Bₜ, events B).
    """
    theta_0, tau_S, pi_i, beta_sm, gamma_sig = (float(x) for x in params)
    dt, r_max = design["dt"], design["r_max"]
    pi_e = np.clip(np.asarray(data["pi_e"], float), PI_MIN, PI_MAX)
    pi_i_eff = np.clip(pi_i * np.exp(beta_sm * np.asarray(data["M_hat"], float)), PI_MIN, PI_MAX)
    s_inst = pi_e * (np.abs(data["z_e"]) - M0) + pi_i_eff * (np.abs(data["z_i"]) - M0)
    drive_theta = design["eta_theta"] * (np.asarray(data["C_t"], float) - np.asarray(data["V_t"], float))
    lam = -math.expm1(-dt / tau_S)
    decay = math.exp(-dt / design["tau_theta"])
    rho = design["rho_retain"]
    n = len(s_inst)
    S_path, th_path, prop, events = np.empty(n), np.empty(n), np.empty(n), np.zeros(n, dtype=int)
    S, theta = 0.0, theta_0
    for t in range(n):
        S_path[t], th_path[t] = S, theta
        x = gamma_sig * (S - theta)
        p = 1.0 / (1.0 + math.exp(-x)) if x >= 0 else math.exp(x) / (1.0 + math.exp(x))
        prop[t] = p
        if B is None:
            b = int(rng.random() < -math.expm1(-r_max * p * dt))  # type: ignore[union-attr]
        else:
            b = int(B[t])
        events[t] = b
        theta = max(THETA_FLOOR, theta_0 + (theta + drive_theta[t] - theta_0) * decay)
        if b:
            S *= rho
        S = (1.0 - lam) * S + lam * s_inst[t]
    return S_path, th_path, prop, events


def generate_synthetic_data(
    n_trials: int,
    theta_0_true: float,
    tau_S_true: float,
    pi_i_true: float,
    beta_sm_true: float,
    gamma_sig_true: float,
    noise_sd: float = DESIGN["noise_sd"],
    seed: int = 0,
    design: dict | None = None,
) -> dict:
    """Generate *n_trials* steps (dt = 10 ms each) from the v1.2 generative model.

    The default study uses 1,500 steps (15 s) per simulated session; shorter
    sessions yield too few hazard events to identify θ₀ and γ_sig.

    Returns:
        dict with keys: pi_e, z_e, z_i, C_t, V_t, M_hat, S_t_observed,
        theta_t_series, ignition (all of length *n_trials*).
    """
    true = {"theta_0_true": theta_0_true, "tau_S_true": tau_S_true, "pi_i_true": pi_i_true,
            "beta_sm_true": beta_sm_true, "gamma_sig_true": gamma_sig_true, "noise_sd": noise_sd}
    for name, value in true.items():  # TC-13: no silent NaN/±inf generating parameters
        if isinstance(value, bool) or not isinstance(value, (int, float, np.floating)) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite real number, got {value!r}")
    if not (tau_S_true > 0 and gamma_sig_true > 0 and pi_i_true >= 0 and noise_sd >= 0):
        raise ValueError("tau_S_true and gamma_sig_true must be positive; pi_i_true and noise_sd non-negative")
    d = {**DESIGN, **(design or {}), "noise_sd": noise_sd}
    rng = np.random.default_rng(seed)
    data = {
        "pi_e": rng.uniform(0.8, 1.5, n_trials),
        "z_e": rng.normal(d["z_e_mean"], 1.0, n_trials),
        "z_i": rng.normal(d["z_i_mean"], 1.0, n_trials),
        "C_t": rng.uniform(0.5, 2.0, n_trials),
        "V_t": rng.uniform(0.1, 1.0, n_trials),
        "M_hat": rng.uniform(-1.0, 1.0, n_trials),
    }
    params = np.array([theta_0_true, tau_S_true, pi_i_true, beta_sm_true, gamma_sig_true], float)
    S_path, th_path, _, events = _paths(params, data, d, rng=rng)
    data["S_t_observed"] = S_path + rng.normal(0.0, noise_sd, n_trials)
    data["theta_t_series"] = th_path
    data["ignition"] = events
    return data


def _in_bounds(params: NDArray) -> bool:
    theta_0, tau_S, pi_i, beta_sm, gamma_sig = params
    return bool(0.0 < theta_0 <= 2.0 and 0.05 <= tau_S <= 2.0 and 0.0 < pi_i <= 10.0
                and abs(beta_sm) <= 3.0 and 0.5 <= gamma_sig <= 20.0)


def _negative_log_likelihood(params: NDArray, data: dict, design: dict | None = None) -> float:
    """Exact joint NLL: Gaussian over the S read-out + hazard Bernoulli over B(t)."""
    if not _in_bounds(params):
        return 1e12
    d = {**DESIGN, **(design or {})}
    B = np.asarray(data["ignition"], dtype=int)
    S_path, _, prop, _ = _paths(params, data, d, B=B)
    gaussian = 0.5 * float(np.sum((np.asarray(data["S_t_observed"]) - S_path) ** 2)) / d["noise_sd"] ** 2
    p = np.clip(-np.expm1(-d["r_max"] * prop * d["dt"]), 1e-12, 1.0 - 1e-12)
    bernoulli = -float(np.sum(B * np.log(p) + (1 - B) * np.log1p(-p)))
    return gaussian + bernoulli


def recover_parameters(data: dict, n_restarts: int = 8, seed: int = 99,
                       design: dict | None = None) -> dict:
    """Recover [θ₀, τ_S, Πⁱ, β_SM, γ_sig] by MLE (Nelder–Mead with restarts).

    Raises:
        RuntimeError: if the best objective is non-finite (INT-003).
    """
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(n_restarts):
        x0 = np.array([rng.uniform(0.25, 0.85), rng.uniform(0.2, 0.5), rng.uniform(0.5, 3.0),
                       rng.uniform(-0.5, 1.2), rng.uniform(2.0, 7.5)])
        result = minimize(_negative_log_likelihood, x0=x0, args=(data, design), method="Nelder-Mead",
                          options={"xatol": 1e-4, "fatol": 1e-4, "maxiter": 4000})
        if best is None or result.fun < best.fun:
            best = result
    nll_val = float(best.fun)  # type: ignore[union-attr]
    if not np.isfinite(nll_val) or not np.all(np.isfinite(best.x)):  # type: ignore[union-attr]
        raise RuntimeError(f"parameter recovery failed: non-finite objective ({nll_val!r})")
    theta_0_hat, tau_S_hat, pi_i_hat, beta_sm_hat, gamma_sig_hat = best.x  # type: ignore[union-attr]
    n = len(data["pi_e"])
    return {
        "theta_0_hat": float(theta_0_hat),
        "tau_S_hat": float(tau_S_hat),
        "pi_i_hat": float(pi_i_hat),
        "beta_sm_hat": float(beta_sm_hat),
        "gamma_sig_hat": float(gamma_sig_hat),
        "nll": nll_val,
        "converged": bool(best.success),  # type: ignore[union-attr]
        "converged_residual": bool(nll_val / max(n, 1) < 3.0),
    }


def run_recovery_simulation(n_simulations: int = 50, n_trials_per_sim: int = 1500, seed: int = 2024,
                            n_restarts: int = 4) -> dict:
    """Full synthetic recovery study over the SSOT working ranges.

    True values: θ₀ ∈ [0.25, 0.85] AU, τ_S ∈ [0.2, 0.5] s, Πⁱ ∈ [0.8, 2.5],
    β_SM ∈ [0.1, 1.2], γ_sig ∈ [2, 7.5] AU⁻¹ (SSOT §6.1–6.2).

    Returns:
        dict with *_true, *_hat lists, r_* Pearson correlations, the design
        and the registered target (r > 0.85).
    """
    rng = np.random.default_rng(seed)
    true = {
        "theta_0": rng.uniform(0.25, 0.85, n_simulations),
        "tau_S": rng.uniform(0.2, 0.5, n_simulations),
        "pi_i": rng.uniform(0.8, 2.5, n_simulations),
        "beta_sm": rng.uniform(0.1, 1.2, n_simulations),
        "gamma_sig": rng.uniform(2.0, 7.5, n_simulations),
    }
    hat = {k: np.empty(n_simulations) for k in true}
    converged = np.zeros(n_simulations, dtype=bool)
    converged_residual = np.zeros(n_simulations, dtype=bool)
    for i in range(n_simulations):
        data = generate_synthetic_data(n_trials_per_sim, float(true["theta_0"][i]), float(true["tau_S"][i]),
                                       float(true["pi_i"][i]), float(true["beta_sm"][i]),
                                       float(true["gamma_sig"][i]), seed=int(rng.integers(0, 2**31)))
        rec = recover_parameters(data, n_restarts=n_restarts)
        for k in true:
            hat[k][i] = rec[f"{k}_hat"]
        converged[i], converged_residual[i] = rec["converged"], rec["converged_residual"]

    out: dict = {}
    for k in true:
        out[f"r_{k}"] = float(pearsonr(true[k], hat[k])[0]) if n_simulations > 2 else float("nan")
    for k in true:
        out[f"{k}_true"] = true[k].tolist()
        out[f"{k}_hat"] = hat[k].tolist()
    out["converged"] = converged.tolist()
    out["converged_residual"] = converged_residual.tolist()
    out["design"] = dict(DESIGN)
    out["target_r"] = RECOVERY_TARGET_R
    return out
