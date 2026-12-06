"""DEV-0011: SSOT v1.2 §17 recovery gate, degeneracy tests TC-08a–g and failed-recovery dispositions.

* The vectorized simulator of apgi.recovery_gate reproduces apgi.core.core_step step for step.
* TC-08a/c (CL-43), TC-08b (CL-44) and TC-08g (CL-45) are exact invariances of apgi.core.
* TC-08d–g: the committed study (evidence/runs/AUD-EXEC-01-recovery-gate.json) is tied to the current
  code and design by hash, reproduces the apgi-lean study's gate verdicts, and every quantity that
  fails the §17 gate carries exactly one author disposition.
"""

from __future__ import annotations

import copy
import json
import math
import pathlib

import numpy as np
import pytest

from apgi import core
from apgi import recovery_gate as RG

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORT = ROOT / "evidence" / "runs" / "AUD-EXEC-01-recovery-gate.json"

#: apgi-lean verification/python/test_recovery_pipeline.py GATE_EXPECTED at dd662cc (reviewed record).
LEAN_VERDICTS = {
    "allo_fast/tau_theta": False, "allo_fast/k_C": False, "allo_fast/k_V": True,
    "allo_blocks/tau_theta": False, "allo_blocks/k_C": False, "allo_blocks/k_V": True,
    "ne/gamma_ne": True, "ne/g_ne": True, "sig/gamma_sig": True, "sig/log_pi_scale": True,
    "allo_c2v2/tau_theta": False, "allo_c2v2/k_C2": False, "allo_c2v2/k_V2": False,
    "c2_reset/k_C2": False, "c2_reset/delta_reset": False,
}


def _small_design(seconds: float = 6.0) -> dict:
    d = RG.load_design()
    d["duration_s"] = seconds
    return d


def _session(seed: int, design: dict, inp: str = "fast"):
    rng = np.random.default_rng(seed)
    x_e, x_i = RG.make_inputs(rng, design, design["inputs"][inp])
    return x_e, x_i, rng.random(len(x_e))


@pytest.mark.parametrize("extra", [
    {},
    {"eta_theta": 1.0, "c1": 3e-4, "v1": 2e-4, "c2": 2e-3, "v2": 1e-4, "delta_reset": 0.05},
    {"gamma_ne": 0.4, "g_ne": 1.5, "pi_bar_e": 1.6, "pi_bar_i": 1.6, "delta_ref": 0.1},
])
def test_vectorized_simulator_reproduces_core_step(extra):
    """Same events, same S and θ as apgi.core.core_step on one session (the study runs on the core)."""
    design = _small_design()
    x_e, x_i, u = _session(11, design)
    p = {**design["fixed"], **extra}
    ch = RG.precompute(x_e, x_i, p)
    vec = RG.core_loop(ch, p, u=u, keep_paths=True)
    params = core.core_params(**{k: v for k, v in p.items() if k in core.CORE_DEFAULTS})
    state = core.core_state(params)
    for t in range(len(x_e)):
        assert vec["S"][0, t] == pytest.approx(state["S"], rel=1e-9, abs=1e-12)
        assert vec["theta"][0, t] == pytest.approx(state["theta"], rel=1e-9, abs=1e-12)
        state, log = core.core_step(state, x_e[t], x_i[t], params, u[t])
        assert int(vec["B"][0, t]) == log["B"], t
    assert vec["B"].sum() > 0


def test_likelihood_of_observed_events_is_exact():
    """The B_obs log-likelihood equals Σ log P(B_t | state) computed from core_step's propensities."""
    design = _small_design()
    x_e, x_i, u = _session(12, design)
    p = dict(design["fixed"])
    ch = RG.precompute(x_e, x_i, p)
    B = RG.core_loop(ch, p, u=u)["B"][0]
    ll = RG.core_loop(ch, p, B_obs=B)["loglik"][0]
    params = core.core_params(**{k: v for k, v in p.items() if k in core.CORE_DEFAULTS})
    state, want = core.core_state(params), 0.0
    for t in range(len(x_e)):
        state, log = core.core_step(state, x_e[t], x_i[t], params, u[t])
        x = params["r_max"] * log["B_prop"] * params["dt"]
        want += math.log(-math.expm1(-x)) if log["B"] else -x
    assert ll == pytest.approx(want, rel=1e-9)


# ---------------------------------------------------------------- TC-08a, TC-08c (CL-43)
@pytest.mark.parametrize("a, b", [(1.0, 0.37), (2.5, -0.4), (0.3, 1.1), (4.0, 0.2)])
def test_tc08ac_offset_and_joint_scale_leave_event_likelihood_unchanged(a, b):
    """S′ = aS + b, θ′ = aθ + b, γ′ = γ/a leave every propensity and so the event likelihood unchanged."""
    rng = np.random.default_rng(3)
    S, th = rng.normal(0.4, 0.5, 200), rng.normal(0.35, 0.1, 200)
    B = rng.random(200) < 0.3
    gamma, r_max, dt = 5.0, 10.0, 0.01

    def loglik(S_, th_, g_):
        x = np.array([core.hazard_probability(core.ignition_probability(s, t, g_), r_max, dt) for s, t in zip(S_, th_)])
        return float(np.sum(np.where(B, np.log(x), np.log1p(-x))))

    assert loglik(a * S + b, a * th + b, gamma / a) == pytest.approx(loglik(S, th, gamma), rel=1e-12)


# ---------------------------------------------------------------- TC-08b (CL-44)
def test_tc08b_ne_gain_and_marker_enter_only_as_a_product():
    """With γ_NE = 0, g_NE, β_SM and M̂ enter Πⁱ_eff only through g_NE·exp(β_SM·M̂)."""
    for pi_i in (0.5, 1.0, 3.0):
        x = core.compute_pi_i_eff(pi_i, beta_sm=0.6, M_hat=0.5, g_NE=1.2)
        y = core.compute_pi_i_eff(pi_i, beta_sm=0.3, M_hat=1.0, g_NE=1.2)
        z = core.compute_pi_i_eff(pi_i, beta_sm=0.0, M_hat=0.0, g_NE=1.2 * math.exp(0.3))
        assert x == pytest.approx(y, rel=1e-12) and x == pytest.approx(z, rel=1e-12)


# ---------------------------------------------------------------- TC-08g (CL-45)
@pytest.mark.parametrize("scale", [2.0, 0.25, 7.0])
def test_tc08g_eta_theta_enters_only_through_weight_products(scale):
    """Scaling η_θ by a and c₁, c₂, v₁, v₂ by 1/a gives the identical trajectory; η_θ = 0 removes the weights."""
    design = _small_design()
    x_e, x_i, u = _session(13, design)
    base = dict(eta_theta=0.5, c1=6e-4, c2=4e-3, v1=4e-4, v2=2e-4, delta_reset=0.0)
    scaled = dict(eta_theta=0.5 * scale, c1=6e-4 / scale, c2=4e-3 / scale, v1=4e-4 / scale, v2=2e-4 / scale)
    p1 = core.core_params(**{**{k: v for k, v in design["fixed"].items() if k in core.CORE_DEFAULTS}, **base})
    p2 = {**p1, **scaled}
    _, l1, _ = core.run_core(x_e, x_i, u, p1)
    _, l2, _ = core.run_core(x_e, x_i, u, p2)
    assert [g["B"] for g in l1] == [g["B"] for g in l2]
    assert np.allclose([g["theta_decided"] for g in l1], [g["theta_decided"] for g in l2], rtol=1e-12, atol=1e-15)
    off1 = {**p1, "eta_theta": 0.0}
    off2 = {**p1, "eta_theta": 0.0, "c1": 0.9, "v1": 0.7}
    assert [g["theta_decided"] for g in core.run_core(x_e, x_i, u, off1)[1]] == \
           [g["theta_decided"] for g in core.run_core(x_e, x_i, u, off2)[1]]


def test_tc08g_c2_and_delta_reset_are_one_increment_one_step_apart():
    """c₂·B(t−1) (EQ-COST-1) and δ_reset·B(t) (EQ-ALLO-1) add the same per-event increment, one step apart."""
    kw = dict(theta_0=0.35, dt=0.025, tau_theta=20.0)
    th_reset = core.threshold_step(0.35, 0.0, 0.0, True, eta_theta=1.0, delta_reset=0.01, **kw)
    th_next = core.threshold_step(0.35, core.cost(0.0, 1, 0.0, 0.01), 0.0, False, eta_theta=1.0, **kw)
    assert th_reset == pytest.approx(th_next, rel=1e-15)


# ---------------------------------------------------------------- the study, the gate, the dispositions
def test_study_runs_end_to_end_on_a_reduced_design():
    """Every code path of run_block (posterior, SBC ranks, known-axis slice, out-of-sample) on a tiny design."""
    d = RG.load_design()
    d["duration_s"] = 8.0
    for name in ("sig", "allo_fast"):
        d["blocks"][name] = dict(d["blocks"][name], subjects=3, oos_subjects=1 if name == "allo_fast" else 0)
        d["blocks"][name]["grid"] = {k: [lo, hi, 3] for k, (lo, hi, _) in d["blocks"][name]["grid"].items()}
    d["sbc"] = {"draws": 9, "bins": 2}
    for name in ("sig", "allo_fast"):
        out = RG.run_block(d, name)
        assert out["subjects"] == 3 and set(out["parameters"]) == set(d["blocks"][name]["grid"])
        for rec in out["parameters"].values():
            assert 0 <= rec["median_range_scaled_error"] and rec["sbc"]["df"] == 1
    assert "with_log_pi_scale_known" in RG.run_block(d, "sig")["parameters"]["gamma_sig"]


def test_gate_and_dispositions_logic():
    rep = {"blocks": {"x": {"parameters": {"a": {"pearson_r": 0.9, "median_range_scaled_error": 0.1},
                                           "b": {"pearson_r": 0.95, "median_range_scaled_error": 0.25},
                                           "c": {"pearson_r": float("nan"), "median_range_scaled_error": 0.0}}}}}
    assert RG.gate_verdicts(rep) == {"x/a": True, "x/b": False, "x/c": False}
    disp = {"allowed": list(RG.DISPOSITIONS_ALLOWED), "records": [
        {"id": "R1", "disposition": "informative_prior", "owner": "o", "decision_date": "d", "recovered_as": [["x", "b"]]}]}
    probs = RG.check_dispositions(rep, disp)
    assert probs == ["x/c fails the §17 gate and has no disposition (it may not be freely fitted)"]
    bad = copy.deepcopy(disp)
    bad["records"].append({"id": "R2", "disposition": "freely_fitted", "owner": "o", "decision_date": "d",
                           "recovered_as": [["x", "a"], ["x", "c"]]})
    probs = RG.check_dispositions(rep, bad)
    assert any("not allowed" in p for p in probs) and any("passes the gate" in p for p in probs)


@pytest.fixture(scope="module")
def report() -> dict:
    return json.loads(REPORT.read_text(encoding="utf-8"))


def test_committed_report_is_tied_to_code_and_design(report):
    assert report["source_sha256"] == RG.source_hash(), "rerun scripts/run_recovery_gate.py"
    assert report["design_sha256"] == RG.design_hash()
    assert report["gate"] == {"r_HIGH": 0.85, "err_gate": 0.2}


def test_gate_verdicts_match_apgi_lean_study(report):
    """TC-08d–g: the port on apgi.core reaches the reviewed apgi-lean verdicts for all 15 quantities."""
    assert RG.gate_verdicts(report) == LEAN_VERDICTS
    assert report["verdicts"] == LEAN_VERDICTS


def test_every_failing_quantity_has_exactly_one_disposition(report):
    """§17: a failing quantity is fixed externally, given an informative prior, or flagged for auxiliary
    measurement — never retained as freely fitted."""
    assert RG.check_dispositions(report) == []
    assert report["dispositions_check"] == []


def test_declared_tradeoffs_are_reported(report):
    """TC-08d (g_NE × γ_NE), TC-08e (η_θ·v₁ × τ_θ) and TC-08f (γ_sig × Π scale) appear as posterior
    correlations; the TC-08e trade-off is strongly negative in both allostatic designs."""
    assert "gamma_ne~g_ne" in report["blocks"]["ne"]["posterior_correlation_median"]
    assert "gamma_sig~log_pi_scale" in report["blocks"]["sig"]["posterior_correlation_median"]
    for b in ("allo_fast", "allo_blocks"):
        assert report["blocks"][b]["posterior_correlation_median"]["tau_theta~k_V"] < -0.3
    sig = report["blocks"]["sig"]["parameters"]["gamma_sig"]
    assert sig["with_log_pi_scale_known"]["median_range_scaled_error"] <= sig["median_range_scaled_error"]
