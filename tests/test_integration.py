"""Tests for APGICoreIntegration on the SSOT v1.2 core."""

import math

import numpy as np
import pytest

from apgi.core import M0, OP_V12
from apgi.integration import APGICoreIntegration


class TestAPGICoreIntegrationStep:
    def test_step_returns_record(self):
        integ = APGICoreIntegration()
        rec = integ.step(1.2, 1.6, 1.0, 1.1, u=1.0)
        assert rec.S_t == 0.0  # the decision uses the existing S (initially 0)
        assert rec.S_inst == pytest.approx(1.2 * (1.6 - M0) + 1.0 * (1.1 - M0))
        assert rec.theta_t == pytest.approx(0.35)
        assert isinstance(rec.ignition, bool) and rec.ignition is False

    def test_step_index_and_time_increment(self):
        integ = APGICoreIntegration()
        r0 = integ.step(1.0, 1.0, 1.0, 0.5)
        r1 = integ.step(1.0, 1.0, 1.0, 0.5)
        assert (r0.t, r1.t) == (0, 1)
        assert r1.time_s == pytest.approx(0.01)

    def test_S_is_signed(self):
        integ = APGICoreIntegration()
        for _ in range(50):
            integ.step(1.0, 0.1, 1.0, 0.1, u=1.0)  # |z| < m0: negative excess drive
        assert integ.mean_S_t() < 0

    def test_theta_adapts_when_allostatic_drive_is_on(self):
        integ = APGICoreIntegration(eta_theta=0.01, c1=0.0, v1=0.2, v2=0.2)
        thetas = [integ.step(1.0, 2.0, 1.0, 1.5, u=1.0).theta_t for _ in range(20)]
        assert thetas[-1] < thetas[0]  # information value lowers θ (EQ-ALLO-1)

    def test_theta_eff_is_read_out_only(self):
        a = APGICoreIntegration(gamma_ne=0.4, g_ne=1.0, beta_5ht=0.1)
        b = APGICoreIntegration()
        for _ in range(30):
            ra, rb = a.step(1.0, 1.0, 1.0, 0.5, u=1.0), b.step(1.0, 1.0, 1.0, 0.5, u=1.0)
            assert ra.theta_t == rb.theta_t
        assert ra.theta_eff == pytest.approx(ra.theta_t * 1.4 + 0.1)

    def test_records_accumulate_and_reset(self):
        integ = APGICoreIntegration()
        for _ in range(10):
            integ.step(1.0, 1.0, 1.0, 0.5)
        assert len(integ.records) == 10
        integ.reset()
        assert len(integ.records) == 0 and integ.state["S"] == 0.0

    def test_empty_summaries_are_nan(self):
        integ = APGICoreIntegration()
        for fn in (integ.ignition_rate, integ.event_rate, integ.mean_S_t, integ.mean_theta):
            assert math.isnan(fn())

    def test_unknown_parameter_rejected(self):
        with pytest.raises(KeyError):
            APGICoreIntegration(theta_0=0.5)  # the CFG-CORE key is theta0

    def test_step_rule_enforced(self):
        with pytest.raises(ValueError, match="EQ-STEP-1"):
            APGICoreIntegration(dt=0.1)

    def test_operating_point_report(self):
        rep = APGICoreIntegration(**OP_V12).operating_point()
        assert rep["propensity_floor"] == pytest.approx(0.0095, abs=5e-5)


class TestRunSequence:
    def _arrays(self, n=200, seed=0):
        rng = np.random.default_rng(seed)
        return {"pi_e": rng.uniform(0.8, 1.5, n), "z_e": rng.normal(1.5, 1, n),
                "pi_i": rng.uniform(0.5, 1.5, n), "z_i": rng.normal(1.0, 1, n)}

    def test_length(self):
        assert len(APGICoreIntegration().run_sequence(**self._arrays(30))) == 30

    def test_rates(self):
        integ = APGICoreIntegration(**OP_V12, seed=1)
        integ.run_sequence(**self._arrays(2000))
        assert 0.0 <= integ.ignition_rate() <= 1.0
        assert integ.event_rate() == pytest.approx(integ.ignition_rate() / 0.01)
        assert integ.mean_S_t() > 0

    def test_mismatched_lengths_raise(self):
        arrs = self._arrays(20)
        arrs["pi_e"] = arrs["pi_e"][:10]
        with pytest.raises(ValueError, match="same length"):
            APGICoreIntegration().run_sequence(**arrs)

    def test_seed_reproducible(self):
        a, b = APGICoreIntegration(**OP_V12, seed=7), APGICoreIntegration(**OP_V12, seed=7)
        assert [r.ignition for r in a.run_sequence(**self._arrays())] == \
               [r.ignition for r in b.run_sequence(**self._arrays())]

    def test_run_raw(self):
        rng = np.random.default_rng(2)
        integ = APGICoreIntegration(seed=0)
        recs = integ.run_raw(rng.normal(size=100), rng.normal(size=100))
        assert len(recs) == 100 and "z_e" in recs[-1].extra
        assert set(integ.clamp_report()) >= {"steps", "precision_clamped_fraction", "ne_clamped_fraction"}


class TestSomaticModulation:
    def test_high_M_hat_raises_pi_i_eff_and_drive(self):
        low = APGICoreIntegration(beta_sm=0.6, M_hat=0.0).step(1.0, 1.0, 1.0, 1.5, u=1.0)
        high = APGICoreIntegration(beta_sm=0.6, M_hat=2.0).step(1.0, 1.0, 1.0, 1.5, u=1.0)
        assert high.pi_i_eff > low.pi_i_eff
        assert high.S_inst > low.S_inst  # |zⁱ| > m0, so more precision raises the drive
