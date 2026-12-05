"""Online precision / z-score estimation — SSOT v1.2 §7.2–7.4.

The signal-preprocessing stage of the canonical pipeline (SSOT §10 steps 2–5
and 14), one channel at a time:

    EQ-STD-1   z(t) = (ε(t) − μ_ref)/(σ_ref + ε_stab)
               μ_ref, σ_ref from a sliding reference window of T_window
               seconds that EXCLUDES ε(t) (5 s exteroceptive, 10 s interoceptive)
    EQ-EMA-2   μ(t+1) = (1 − α_EMA)·μ(t) + α_EMA·ε(t),  α_EMA = 1 − exp(−dt/T_window)
    EQ-EMA-1   Σ(t+1) = (1 − α_EMA)·Σ(t) + α_EMA·(ε(t) − μ(t))²     (pre-update mean)
    EQ-PREC-2  Π(t) = clip(1/(Σ(t) + ε_stab), Π_min, Π_max)
    gains      Πᵉ_eff = clip(g_ACh·Πᵉ), Πⁱ_eff = clip(g_NE·Πⁱ …)     (clip after every step)

Standardization and precision MUST NOT share an estimator: if they did,
Π·|z| would scale as |ε − μ|/σ³ and count channel reliability three times
(SSOT §7.2; prohibited by §10.1). :class:`OnlinePrecisionChannel` keeps the
two estimators separate and reproduces :func:`apgi.core.core_step` exactly.
"""

from __future__ import annotations

import math
from collections import deque

from apgi.core import DT_DEFAULT, EPS_STAB, PI_MAX, PI_MIN, T_WINDOW_E, ema_alpha, prec_clamp

ALPHA_EMA_DEFAULT: float = ema_alpha(DT_DEFAULT, T_WINDOW_E)  # α_EMA at dt = 10 ms, T = 5 s
EPS_STAB_DEFAULT: float = EPS_STAB  # ε_stab = 1e-8 (SSOT §6.1)


def update_running_mean(mu: float, eps_t: float, alpha_ema: float = ALPHA_EMA_DEFAULT) -> float:
    """EQ-EMA-2: μ(t+1) = (1 − α_EMA)·μ(t) + α_EMA·ε(t)."""
    return float((1.0 - alpha_ema) * mu + alpha_ema * eps_t)


def update_running_variance(sigma2: float, eps_t: float, mu_t: float,
                            alpha_ema: float = ALPHA_EMA_DEFAULT) -> float:
    """EQ-EMA-1: Σ(t+1) = (1 − α_EMA)·Σ(t) + α_EMA·(ε(t) − μ(t))², with the PRE-update mean μ(t)."""
    return float((1.0 - alpha_ema) * sigma2 + alpha_ema * (eps_t - mu_t) ** 2)


def precision_from_variance(sigma2: float, eps_stab: float = EPS_STAB_DEFAULT) -> float:
    """EQ-PREC-2: Π = clip(1/(Σ + ε_stab), Π_min, Π_max)."""
    return float(prec_clamp(1.0 / (sigma2 + eps_stab)))


def z_score(eps_t: float, mu_t: float, sigma2_t: float, eps_stab: float = EPS_STAB_DEFAULT) -> float:
    """EQ-STD-1: z = (ε − μ_ref)/(σ_ref + ε_stab), σ_ref = √(reference variance).

    ``mu_t`` and ``sigma2_t`` MUST be reference statistics from a window that
    excludes ε(t) and that is separate from the precision EMA.
    """
    return float((eps_t - mu_t) / (math.sqrt(max(sigma2_t, 0.0)) + eps_stab))


def apply_neuromodulatory_gain(pi: float, gain: float) -> float:
    """Πᵉ_eff = clip(g_ACh·Πᵉ) or Πⁱ_eff = clip(g_NE·Πⁱ): precision is clipped after every modulation step."""
    if gain < 0:
        raise ValueError("neuromodulatory gain must be non-negative")
    return float(prec_clamp(pi * gain, PI_MIN, PI_MAX))


class OnlinePrecisionChannel:
    """Stateful per-channel estimator: ε(t) → (z, Π) with two separate estimators.

    * z from a sliding reference window of ``window`` seconds that excludes
      ε(t) (EQ-STD-1); before two samples exist the reference is N(0, 1).
    * Π from the two-step EMA variance before ε(t) enters it (EQ-EMA-1/2,
      EQ-PREC-2), initialized μ(0) = 0, Σ(0) = 1.

    Use ``window=5.0`` for the exteroceptive and ``window=10.0`` for the
    interoceptive channel.
    """

    def __init__(self, dt: float = DT_DEFAULT, window: float = T_WINDOW_E,
                 eps_stab: float = EPS_STAB_DEFAULT, alpha_ema: float | None = None) -> None:
        if not all(math.isfinite(v) and v > 0 for v in (dt, window, eps_stab)):
            raise ValueError("dt, window and eps_stab must be finite and positive")
        self.dt, self.window, self.eps_stab = dt, window, eps_stab
        self.alpha_ema = ema_alpha(dt, window) if alpha_ema is None else alpha_ema
        if not 0.0 < self.alpha_ema < 1.0:
            raise ValueError("alpha_ema must lie in (0, 1)")
        self.mu: float = 0.0
        self.sigma2: float = 1.0
        self._ref: deque[float] = deque(maxlen=max(2, round(window / dt)))

    def reference_stats(self) -> tuple[float, float]:
        """(μ_ref, σ_ref) of the reference window, excluding the next sample."""
        if len(self._ref) < 2:
            return 0.0, 1.0
        mu = sum(self._ref) / len(self._ref)
        return mu, math.sqrt(sum((w - mu) ** 2 for w in self._ref) / len(self._ref))

    def update(self, eps_t: float) -> dict:
        """Ingest one raw prediction error.

        Returns:
            dict with z and pi computed BEFORE ε(t) enters any estimator, plus
            the post-update EMA mu and sigma2.
        """
        if not math.isfinite(eps_t):
            raise ValueError(f"eps_t must be finite, got {eps_t!r}")
        mu_ref, sigma_ref = self.reference_stats()
        z = (eps_t - mu_ref) / (sigma_ref + self.eps_stab)
        pi = precision_from_variance(self.sigma2, eps_stab=self.eps_stab)
        sigma2_next = update_running_variance(self.sigma2, eps_t, self.mu, alpha_ema=self.alpha_ema)
        self.mu = update_running_mean(self.mu, eps_t, alpha_ema=self.alpha_ema)
        self.sigma2 = sigma2_next
        self._ref.append(eps_t)
        return {"mu": self.mu, "sigma2": self.sigma2, "pi": pi, "z": z}
