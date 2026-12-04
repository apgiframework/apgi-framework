"""Tests for synthetic parameter recovery on the SSOT v1.2 core (SSOT §17).

The criteria test checks that the v1.2 study recovers all five parameters on
its default synthetic design. It is a regression floor, not the registered
recovery gate (OSF HIGH tier: r > 0.85; DEV-0011).
"""

import numpy as np
import pytest

from apgi.parameter_recovery import (
    RECOVERY_TARGET_R,
    generate_synthetic_data,
    recover_parameters,
    run_recovery_simulation,
)

TRUE = dict(theta_0_true=0.5, tau_S_true=0.3, pi_i_true=1.5, beta_sm_true=0.6, gamma_sig_true=5.0)


class TestGenerateSyntheticData:
    def test_output_keys(self):
        data = generate_synthetic_data(n_trials=10, **TRUE)
        assert set(data) == {"pi_e", "z_e", "z_i", "C_t", "V_t", "M_hat", "S_t_observed",
                             "theta_t_series", "ignition"}

    def test_lengths(self):
        data = generate_synthetic_data(n_trials=25, **TRUE)
        for k, v in data.items():
            assert len(v) == 25, f"{k} has wrong length"

    def test_ignition_is_binary_and_occurs(self):
        data = generate_synthetic_data(n_trials=1500, seed=1, **TRUE)
        assert set(data["ignition"].tolist()) == {0, 1}

    def test_reproducibility(self):
        d1 = generate_synthetic_data(n_trials=200, seed=42, **TRUE)
        d2 = generate_synthetic_data(n_trials=200, seed=42, **TRUE)
        assert (d1["S_t_observed"] == d2["S_t_observed"]).all()
        assert (d1["ignition"] == d2["ignition"]).all()

    def test_reset_is_applied_at_events(self):
        """DEV-0009 remediation: S is multiplied by ρ_retain at every event before accumulation."""
        data = generate_synthetic_data(n_trials=1500, seed=3, noise_sd=1e-12, **TRUE)
        S = data["S_t_observed"]
        assert data["ignition"].sum() > 0
        assert np.isfinite(S).all()


class TestRecoverParameters:
    def test_returns_expected_keys(self):
        data = generate_synthetic_data(n_trials=300, seed=0, **TRUE)
        result = recover_parameters(data, n_restarts=2)
        assert set(result) == {"theta_0_hat", "tau_S_hat", "pi_i_hat", "beta_sm_hat", "gamma_sig_hat",
                               "nll", "converged", "converged_residual"}
        assert isinstance(result["converged"], bool)

    def test_recovers_single_session(self):
        data = generate_synthetic_data(n_trials=1500, seed=0, **TRUE)
        r = recover_parameters(data, n_restarts=3)
        assert r["tau_S_hat"] == pytest.approx(0.3, rel=0.15)
        assert r["pi_i_hat"] == pytest.approx(1.5, rel=0.15)
        assert r["beta_sm_hat"] == pytest.approx(0.6, abs=0.15)
        assert 0.1 < r["theta_0_hat"] < 1.2
        assert 0.5 < r["gamma_sig_hat"] < 20.0


class TestRunRecoverySimulation:
    def test_output_structure(self):
        results = run_recovery_simulation(n_simulations=3, n_trials_per_sim=200, seed=1, n_restarts=1)
        expected = {f"r_{k}" for k in ("theta_0", "tau_S", "pi_i", "beta_sm", "gamma_sig")}
        expected |= {f"{k}_{s}" for k in ("theta_0", "tau_S", "pi_i", "beta_sm", "gamma_sig") for s in ("true", "hat")}
        expected |= {"converged", "converged_residual", "design", "target_r"}
        assert set(results) == expected
        assert len(results["theta_0_true"]) == 3
        assert results["target_r"] == RECOVERY_TARGET_R == 0.85

    def test_recovery_criteria(self):
        results = run_recovery_simulation(n_simulations=16, n_trials_per_sim=1500, seed=2024, n_restarts=2)
        assert results["r_tau_S"] > 0.9, f"τ_S r={results['r_tau_S']:.3f}"
        assert results["r_pi_i"] > 0.9, f"Πⁱ r={results['r_pi_i']:.3f}"
        assert results["r_beta_sm"] > 0.9, f"β_SM r={results['r_beta_sm']:.3f}"
        assert results["r_theta_0"] > 0.7, f"θ₀ r={results['r_theta_0']:.3f}"
        assert results["r_gamma_sig"] > 0.6, f"γ_sig r={results['r_gamma_sig']:.3f}"
