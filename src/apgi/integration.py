"""APGICoreIntegration — stateful session-level integration of the SSOT v1.2 core.

Each call to :meth:`APGICoreIntegration.step` is one integration timestep of
length ``dt`` seconds (default 10 ms), not one behavioural trial. Two entry
points share one state:

* :meth:`step` takes externally estimated precisions and standardized errors
  (Πᵉ, zᵉ, Πⁱ_baseline, zⁱ) and runs pipeline steps 5–13 of SSOT §10.
* :meth:`step_raw` takes raw observations (xᵉ, xⁱ) and runs all 15 steps
  through :func:`apgi.core.core_step`.

Ignition is sampled through the dt-invariant hazard (EQ-HAZARD-1), decided on
the existing S before accumulation, and θ_eff is a read-out that never
writes back to θ (EQ-THEFF-1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import ArrayLike

from apgi.core import (
    BETA_SM_DEFAULT,
    CORE_DEFAULTS,
    M0,
    _finite,
    clamp_report,
    compute_pi_e_eff,
    compute_pi_i_eff,
    core_state,
    core_step,
    ignition_probability,
    ne_clamp,
    operating_point,
    step_rule,
)


@dataclass(frozen=True)
class TrialRecord:
    """Immutable record of one integration timestep.

    ``S_t`` and ``theta_t`` are the values the ignition decision used (the
    existing state); ``theta_eff`` is the read-out comparison threshold.
    """

    t: int
    time_s: float
    pi_e_eff: float
    pi_i_eff: float
    S_inst: float
    S_t: float
    theta_t: float
    theta_eff: float
    B_prop: float
    ignition: bool
    C_t: float
    V_t: float
    extra: dict = field(default_factory=dict, compare=False, repr=False)


StepRecord = TrialRecord


class APGICoreIntegration:
    """Stateful integrator of the canonical v1.2 pipeline with session history.

    Parameters
    ----------
    params : dict, optional
        CFG-CORE parameters (see :data:`apgi.core.CORE_DEFAULTS`); keyword
        arguments override individual entries. ``theta0``, ``gamma_sig`` and
        ``r_max`` default to placeholders; pass ``**apgi.core.OP_V12`` for the
        declared v1.2 design operating point.
    beta_sm : float
        Somatic-marker gain β_SM (EQ-PREC-SM-1), used by :meth:`step`.
    M_hat : float
        Session somatic-marker estimate M̂(c,a); 0 switches the marker off.
    seed : int, optional
        Seed for the hazard sampler when no ``rng`` is passed per step.
    """

    def __init__(self, params: dict | None = None, beta_sm: float = BETA_SM_DEFAULT,
                 M_hat: float = 0.0, seed: int | None = None, **overrides: float) -> None:
        merged = {**(params or {}), **overrides}
        unknown = set(merged) - set(CORE_DEFAULTS)
        if unknown:
            raise KeyError(f"unknown CFG-CORE parameters: {sorted(unknown)}")
        self.params: dict = {**CORE_DEFAULTS, **merged}
        for name in ("dt", "tau_S", "tau_theta", "tau_ref", "gamma_sig", "r_max", "pi_bar_e", "pi_bar_i"):
            if not self.params[name] > 0:
                raise ValueError(f"{name} must be positive")
        if not step_rule(self.params["dt"], self.params["tau_S"], self.params["tau_theta"]):
            raise ValueError("EQ-STEP-1 violated: dt must be <= min(tau_S, tau_theta)/10")
        self.beta_sm = _finite("beta_sm", beta_sm)
        self.M_hat = _finite("M_hat", M_hat)
        self._rng = np.random.default_rng(seed)
        self._state: dict = core_state(self.params)
        self._records: list[TrialRecord] = []
        self._logs: list[dict] = []

    # ------------------------------------------------------------------
    # Steps
    # ------------------------------------------------------------------
    def _draw(self, rng: np.random.Generator | None, u: float | None) -> float:
        if u is not None:
            return _finite("u", u)
        return float((rng or self._rng).random())

    def step(self, pi_e: float, z_e: float, pi_i_baseline: float, z_i: float,
             M_hat: float | None = None, C_t: float | None = None, V_t: float | None = None,
             rng: np.random.Generator | None = None, u: float | None = None) -> TrialRecord:
        """One timestep from externally estimated Πᵉ, zᵉ, Πⁱ_baseline, zⁱ (SSOT §10 steps 5–13).

        ``C_t``/``V_t`` default to EQ-COST-1/EQ-VAL-1 with the configured
        weights; pass them only when a protocol declares exogenous cost or
        value series. ``u`` fixes the uniform hazard draw (testing).
        A rejected input leaves the session state unchanged (PRO-002, INT-003).
        """
        p, s = self.params, self._state
        pi_e, z_e = _finite("pi_e", pi_e), _finite("z_e", z_e)
        pi_i_baseline, z_i = _finite("pi_i_baseline", pi_i_baseline), _finite("z_i", z_i)
        m = self.M_hat if M_hat is None else _finite("M_hat", M_hat)
        draw = self._draw(rng, u)

        g_ne = ne_clamp(p["gamma_ne"], p["g_ne"]) if p["gamma_ne"] else p["g_ne"]
        pi_e_eff = compute_pi_e_eff(pi_e, p["g_ach"], p["pi_min"], p["pi_max"])
        pi_i_eff = compute_pi_i_eff(pi_i_baseline, self.beta_sm, m, g_ne, p["pi_min"], p["pi_max"])
        z_i_eff = z_i + p["beta_da"]
        s_inst = (pi_e_eff / p["pi_bar_e"]) * (abs(z_e) - M0) + (pi_i_eff / p["pi_bar_i"]) * (abs(z_i_eff) - M0)
        th_eff = s["theta"] * (1.0 + p["gamma_ne"] * g_ne) + s["r"] + p["beta_5ht"] - p["u_urg"]
        b_prop = ignition_probability(s["S"], th_eff, p["gamma_sig"])
        B = int(draw < -math.expm1(-(p["r_max"] * b_prop * p["dt"])))
        C = p["c1"] * s["S"] + p["c2"] * s["B_prev"] if C_t is None else _finite("C_t", C_t)
        V = p["v1"] * abs(z_e) + p["v2"] * abs(z_i_eff) if V_t is None else _finite("V_t", V_t)
        theta_prime = s["theta"] + p["eta_theta"] * (C - V) + p["delta_reset"] * B
        theta_next = max(p["theta_floor"], p["theta0"] + (theta_prime - p["theta0"]) * math.exp(-(p["dt"] / p["tau_theta"])))
        r_next = s["r"] * math.exp(-(p["dt"] / p["tau_ref"])) + p["delta_ref"] * B
        S_next = p["rho_retain"] * s["S"] if B else s["S"]
        lam = -math.expm1(-(p["dt"] / p["tau_S"]))
        S_next = (1.0 - lam) * S_next + lam * s_inst
        if not all(math.isfinite(v) for v in (S_next, theta_next, r_next)):
            raise OverflowError("step would leave a non-finite state")

        log = dict(clamp_pi=pi_e_eff in (p["pi_min"], p["pi_max"]) or pi_i_eff in (p["pi_min"], p["pi_max"]),
                   clamp_ne=g_ne != p["g_ne"], theta_floor_bound=theta_next == p["theta_floor"])
        record = self._record(pi_e_eff, pi_i_eff, s_inst, s["S"], s["theta"], th_eff, b_prop, B, C, V)
        # Commit only after every computation succeeded.
        self._state = {**s, "S": S_next, "theta": theta_next, "r": r_next, "B_prev": B}
        self._records.append(record)
        self._logs.append(log)
        return record

    def step_raw(self, x_e: float, x_i: float, rng: np.random.Generator | None = None,
                 u: float | None = None) -> TrialRecord:
        """One timestep of the full 15-step pipeline from raw observations (:func:`apgi.core.core_step`)."""
        draw = self._draw(rng, u)
        new_state, log = core_step(self._state, x_e, x_i, self.params, draw)
        record = self._record(log["pi_e_eff"], log["pi_i_eff"], log["S_inst"], log["S_decided"],
                              log["theta_decided"], log["theta_eff"], log["B_prop"], log["B"],
                              log["C"], log["V"], extra={k: log[k] for k in ("z_e", "z_i", "eps_e", "eps_i")})
        self._state = new_state
        self._records.append(record)
        self._logs.append(log)
        return record

    def _record(self, pi_e_eff, pi_i_eff, s_inst, S, theta, th_eff, b_prop, B, C, V, extra=None) -> TrialRecord:
        t = len(self._records)
        return TrialRecord(t=t, time_s=t * self.params["dt"], pi_e_eff=float(pi_e_eff),
                           pi_i_eff=float(pi_i_eff), S_inst=float(s_inst), S_t=float(S),
                           theta_t=float(theta), theta_eff=float(th_eff), B_prop=float(b_prop),
                           ignition=bool(B), C_t=float(C), V_t=float(V), extra=extra or {})

    # ------------------------------------------------------------------
    # Sequences
    # ------------------------------------------------------------------
    def run_sequence(self, pi_e: ArrayLike, z_e: ArrayLike, pi_i: ArrayLike, z_i: ArrayLike,
                     M_hat: ArrayLike | None = None, rng: np.random.Generator | None = None) -> list[TrialRecord]:
        """Run :meth:`step` over equal-length arrays; returns the records appended in this call."""
        arrays = [np.asarray(a, dtype=float) for a in (pi_e, z_e, pi_i, z_i)]
        if M_hat is not None:
            arrays.append(np.asarray(M_hat, dtype=float))
        if len({len(a) for a in arrays}) != 1:
            raise ValueError("All input arrays must have the same length")
        m = arrays[4] if M_hat is not None else None
        return [self.step(float(arrays[0][i]), float(arrays[1][i]), float(arrays[2][i]), float(arrays[3][i]),
                          M_hat=None if m is None else float(m[i]), rng=rng)
                for i in range(len(arrays[0]))]

    def run_raw(self, x_e: ArrayLike, x_i: ArrayLike, rng: np.random.Generator | None = None) -> list[TrialRecord]:
        """Run :meth:`step_raw` over equal-length observation arrays."""
        xe, xi = np.asarray(x_e, dtype=float), np.asarray(x_i, dtype=float)
        if len(xe) != len(xi):
            raise ValueError("All input arrays must have the same length")
        return [self.step_raw(float(a), float(b), rng=rng) for a, b in zip(xe, xi)]

    # ------------------------------------------------------------------
    # Session summaries
    # ------------------------------------------------------------------
    def ignition_rate(self) -> float:
        """Fraction of timesteps on which B(t) = 1."""
        if not self._records:
            return float("nan")
        return sum(r.ignition for r in self._records) / len(self._records)

    def event_rate(self) -> float:
        """Ignition events per second (s⁻¹)."""
        if not self._records:
            return float("nan")
        return sum(r.ignition for r in self._records) / (len(self._records) * self.params["dt"])

    def mean_S_t(self) -> float:
        """Mean accumulated excess surprise S (signed; stimulus-free mean 0)."""
        if not self._records:
            return float("nan")
        return float(np.mean([r.S_t for r in self._records]))

    def mean_theta(self) -> float:
        """Mean threshold state θ across recorded steps."""
        if not self._records:
            return float("nan")
        return float(np.mean([r.theta_t for r in self._records]))

    def clamp_report(self) -> dict:
        """TC-10 clamp fractions over the session."""
        return clamp_report(self._logs)

    def operating_point(self) -> dict:
        """TC-14 report: γ_sig·θ₀, the soft floor and the stimulus-free hazard (s⁻¹)."""
        p = self.params
        return operating_point(p["gamma_sig"], p["theta0"], p["r_max"])

    @property
    def state(self) -> dict:
        """Copy of the current pipeline state."""
        return {**self._state, "ref_e": list(self._state["ref_e"]), "ref_i": list(self._state["ref_i"])}

    @property
    def records(self) -> list[TrialRecord]:
        """Read-only view of the accumulated records."""
        return list(self._records)

    def reset(self) -> None:
        """Clear session history and return the state to its initial value (θ = θ₀, S = 0)."""
        self._records.clear()
        self._logs.clear()
        self._state = core_state(self.params)
