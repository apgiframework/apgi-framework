"""SSOT v1.2 conformance of apgi.core (MV-CORE-SSOT-1, CFG-CORE).

Golden vectors: fixtures/ssot-v1.2/golden-vectors.json, vendored verbatim from
apgi-lean (50-digit mpmath; SSOT §24.1, TC-18). The remaining tests follow the
SSOT §24 conformance list (TC-05 … TC-17) and the §10.1 prohibited shortcuts.
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re

import numpy as np
import pytest

from apgi import core
from apgi.integration import APGICoreIntegration
from apgi.precision import OnlinePrecisionChannel

ROOT = pathlib.Path(__file__).resolve().parent.parent
GV_DIR = ROOT / "fixtures" / "ssot-v1.2"
G = json.loads((GV_DIR / "golden-vectors.json").read_text(encoding="utf-8"))
REL, ABS = G["_meta"]["rel_tol"], G["_meta"]["abs_tol"]


def close(got: float, want) -> bool:
    return got == pytest.approx(float(want), rel=REL, abs=ABS)


# ---------------------------------------------------------------- TC-18 golden vectors
def test_vendored_vectors_match_provenance():
    prov = json.loads((GV_DIR / "PROVENANCE.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256((GV_DIR / "golden-vectors.json").read_bytes()).hexdigest()
    assert digest == prov["sha256"]
    assert G["_meta"]["mp_dps"] >= 50


@pytest.mark.parametrize("v", G["ignition_prob"])
def test_ignition_propensity(v):
    assert close(core.ignition_probability(v["S"], v["theta"], v["k"]), v["expected"])


@pytest.mark.parametrize("v", G["decay_step"])
def test_exact_decay(v):
    got = core.threshold_step(v["theta"], 0.0, 0.0, False, theta_0=v["theta0"], eta_theta=0.0,
                              delta_reset=0.0, dt=v["dt"], tau_theta=v["tau"], theta_floor=-1e300)
    assert close(got, v["expected"])


@pytest.mark.parametrize("v", G["hazard_prob"])
def test_hazard(v):
    assert close(core.hazard_probability(v["B"], v["r_max"], v["dt"]), v["expected"])


@pytest.mark.parametrize("v", G["leak_step"])
def test_leak(v):
    assert close(core.accumulate_S_t(v["S"], v["S_inst"], tau_S=v["tau"], dt=v["dt"]), v["expected"])


@pytest.mark.parametrize("v", G["ne_clamp"])
def test_ne_clamp(v):
    assert close(core.ne_clamp(v["gamma_ne"], v["g_ne"]), v["expected"])
    assert close(core.ne_factor(v["gamma_ne"], v["g_ne"]), v["factor"])


@pytest.mark.parametrize("v", G["threshold_step"])
def test_threshold_step(v):
    got = core.threshold_step(v["theta"], v["C"], v["V"], v["B"], theta_0=v["theta0"], eta_theta=v["eta"],
                              delta_reset=v["delta"], dt=v["dt"], tau_theta=v["tau"])
    assert close(got, v["expected"])


@pytest.mark.parametrize("v", G["prec_eff"])
def test_interoceptive_precision(v):
    raw = v["g_ne"] * v["pi_base"] * math.exp(v["beta_sm"] * v["m_hat"])
    assert close(raw, v["expected"])
    assert close(core.compute_pi_i_eff(v["pi_base"], v["beta_sm"], v["m_hat"], g_NE=v["g_ne"]), v["clamped"])


@pytest.mark.parametrize("v", G["ema_update"])
def test_ema_ordering(v):
    a = core.ema_alpha(v["dt"], v["T_window"])
    assert close(a, v["alpha"])
    mu, s2 = core.ema_update(v["mu"], v["sigma2"], v["eps"], a)
    assert close(mu, v["mu_next"]) and close(s2, v["sigma2_next"])


@pytest.mark.parametrize("v", G["trajectory"], ids=lambda v: v["config"])
def test_seeded_trajectory(v):
    """TC-18: the full 15-step pipeline against the 50-digit replica, step by step."""
    rows = v["steps"]
    assert hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() == v["sha256"]
    p = dict(v["params"])
    s = core.core_state(p)
    for k, row in enumerate(rows):
        s, log = core.core_step(s, v["x_e"][k], v["x_i"][k], p, u=v["u"][k])
        assert log["B"] == row["B"], f"step {k}"
        assert close(log["B_prop"], row["B_prop"]), f"step {k}"
        for key in ("S", "theta", "r"):
            assert s[key] == pytest.approx(float(row[key]), rel=1e-9, abs=1e-12), f"step {k} {key}"


def test_trajectories_cover_both_configurations():
    names = {v["config"] for v in G["trajectory"]}
    assert names == {"CFG-CORE", "CFG-CORE-R"}


# ---------------------------------------------------------------- canonical constants
def test_canonical_constants():
    assert core.M0 == pytest.approx(math.sqrt(2 / math.pi), rel=0, abs=0)
    assert (core.PI_MIN, core.PI_MAX, core.EPS_STAB) == (0.1, 10.0, 1e-8)
    assert (core.DT_DEFAULT, core.TAU_S_DEFAULT, core.TAU_THETA_DEFAULT) == (0.01, 0.3, 20.0)
    assert core.THETA_0_DEFAULT == 0.35 and core.THETA_FLOOR == 0.0
    assert core.GAMMA_NE_DEFAULT == 0.0  # R6: no default sign
    assert core.OP_V12 == {"gamma_sig": 7.5, "theta0": 0.62, "r_max": 10.0}
    assert core.leak_gain() == pytest.approx(0.0328, abs=5e-5)


# ---------------------------------------------------------------- TC-05 boundary
def test_tc05_boundary():
    for g in (0.5, 2.0, 7.5, 50.0):
        assert core.ignition_probability(0.4, 0.4, g) == 0.5
    assert core.ignition_probability(10.0, 0.0, 7.5) > 1 - 1e-12
    assert core.ignition_probability(-10.0, 0.0, 7.5) < 1e-12
    assert core.ignition_decision_strict(0.6, 0.6) is False  # equality is subthreshold
    assert core.ignition_decision_strict(math.nextafter(0.6, 1), 0.6) is True


# ---------------------------------------------------------------- TC-06 timestep invariance
def test_tc06_hazard_is_dt_invariant_and_per_step_bernoulli_is_not():
    B, r_max, window = 0.3, 10.0, 0.5
    def p_any(dt):
        n = round(window / dt)
        return 1 - (1 - core.hazard_probability(B, r_max, dt)) ** n
    assert p_any(0.01) == pytest.approx(p_any(0.001), rel=1e-9)
    # the prohibited sampler: Bernoulli(B_t) every step (here B_t = 0.01 over 50 ms)
    per_step = lambda dt: 1 - (1 - 0.01) ** round(0.05 / dt)  # noqa: E731
    assert per_step(0.001) > 5 * per_step(0.01)


# ---------------------------------------------------------------- TC-07 null operating point
def test_tc07_stimulus_free_drive_has_zero_mean():
    rng = np.random.default_rng(10101)
    z = rng.standard_normal((2, 400_000))
    s_inst = np.abs(z[0]) - core.M0 + np.abs(z[1]) - core.M0
    assert abs(s_inst.mean()) < 5e-3
    out = core.simulate(3000, seed=1)  # stimulus-free Gaussian input, CFG-CORE
    assert abs(out["S"][500:].mean()) < 0.1
    assert {"gamma_sig_theta0", "propensity_floor", "baseline_rate"} <= set(out["operating_point"])


# ---------------------------------------------------------------- TC-09 sign symmetry
def test_tc09_sign_symmetry_and_excess_centering():
    assert core.drive(1.2, -0.8, 0.9, -1.5) == core.drive(1.2, 0.8, 0.9, 1.5)
    assert core.drive(1.0, core.M0, 1.0, core.M0) == 0.0
    # CL-17: below m0 more precision makes the drive smaller
    assert core.drive(2.0, 0.3, 0.0, 0.0) < core.drive(1.0, 0.3, 0.0, 0.0)


# ---------------------------------------------------------------- TC-10 clamps
def test_tc10_clamps():
    assert core.compute_pi_i_eff(1.0, 1.2, 2.0) == core.PI_MAX
    assert core.compute_pi_i_eff(1.0, 1.2, -2.0, g_NE=0.01) == core.PI_MIN
    assert core.compute_pi_e_eff(50.0, 2.0) == core.PI_MAX
    for gamma in (-3.0, -0.2, 0.0, 0.4, 5.0):
        g = core.ne_clamp(gamma, 4.0)
        assert abs(gamma) * g <= 0.5 + 1e-15
        assert 0.5 <= core.ne_factor(gamma, 4.0) <= 1.5
    out = core.simulate(500, params={"gamma_ne": 2.0, "g_ne": 1.0}, seed=3)
    assert out["clamp_report"]["ne_clamped_fraction"] == 1.0


# ---------------------------------------------------------------- TC-11 read-out never written back
def test_tc11_theta_eff_never_written_back():
    base = core.core_state()
    mods = {"gamma_ne": -0.4, "g_ne": 1.0, "beta_5ht": 0.2, "u_urg": 0.05}
    s0, log0 = core.core_step(base, 0.3, -0.2, {}, u=1.0)
    s1, log1 = core.core_step(base, 0.3, -0.2, mods, u=1.0)
    assert log1["theta_eff"] != log0["theta_eff"]
    assert s1["theta"] == s0["theta"]


# ---------------------------------------------------------------- TC-12 exactly once
def test_tc12_one_event_applies_each_increment_once():
    p = {"delta_reset": 0.1, "delta_ref": 0.3, "rho_retain": 0.4, "r_max": 1e6, "gamma_sig": 50.0}
    s = {**core.core_state(p), "S": 2.0}
    s1, log = core.core_step(s, 0.0, 0.0, p, u=0.0)
    assert log["B"] == 1
    g = math.exp(-0.01 / 20.0)
    assert s1["theta"] == pytest.approx(0.35 + 0.1 * g, rel=1e-12)
    assert s1["r"] == pytest.approx(0.3, rel=1e-12)
    lam = core.leak_gain()
    assert s1["S"] == pytest.approx((1 - lam) * 0.4 * 2.0 + lam * log["S_inst"], rel=1e-12)


# ---------------------------------------------------------------- TC-13 non-finite handling
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_tc13_rejects_non_finite_and_leaves_state(bad):
    s = core.core_state()
    snapshot = json.dumps(s)
    with pytest.raises(core.NonFiniteInputError):
        core.core_step(s, bad, 0.0)
    assert json.dumps(s) == snapshot
    with pytest.raises(ValueError):
        core.ignition_probability(bad, 0.3)


def test_step_rule_enforced():
    with pytest.raises(ValueError, match="EQ-STEP-1"):
        core.core_step(core.core_state(), 0.0, 0.0, {"dt": 0.05})


# ---------------------------------------------------------------- TC-14 operating point (R1)
def test_tc14_op_v12():
    rep = core.operating_point(**core.OP_V12)
    assert rep["gamma_sig_theta0"] == pytest.approx(4.65)
    assert rep["propensity_floor"] == pytest.approx(0.0095, abs=5e-5)
    assert rep["baseline_rate"] == pytest.approx(0.095, abs=5e-4)
    # the former software placeholder r_max = 100 at θ₀ = 0.35 is not a viable waking point
    assert core.operating_point(7.5, 0.35, 100.0)["baseline_rate"] > 6.0


# ---------------------------------------------------------------- TC-17 estimator ordering
def test_tc17_reference_excludes_current_and_matches_pipeline():
    rng = np.random.default_rng(5)
    xe, xi = rng.normal(0.2, 1.3, 800), rng.normal(-0.1, 0.7, 800)
    ch_e, ch_i = OnlinePrecisionChannel(window=5.0), OnlinePrecisionChannel(window=10.0)
    s = core.core_state()
    for a, b in zip(xe, xi):
        s, log = core.core_step(s, a, b, {}, u=1.0)
        oe, oi = ch_e.update(a), ch_i.update(b)
        assert oe["z"] == pytest.approx(log["z_e"], rel=1e-12, abs=1e-12)
        assert oi["z"] == pytest.approx(log["z_i"], rel=1e-12, abs=1e-12)
        assert oe["pi"] == pytest.approx(log["pi_e"], rel=1e-12)
        assert oi["pi"] == pytest.approx(log["pi_i"], rel=1e-12)
    # the variance residual uses the pre-update mean
    assert core.ema_update(0.0, 1.0, 2.0, 0.1)[1] == pytest.approx(0.9 + 0.1 * 4.0)


# ---------------------------------------------------------------- CL-33 decision ordering
def test_decision_uses_existing_S_not_current_input():
    s = core.core_state()
    _, a = core.core_step(s, 0.0, 0.0, {}, u=1.0)
    _, b = core.core_step(s, 25.0, -25.0, {}, u=1.0)
    assert a["B_prop"] == b["B_prop"]


# ---------------------------------------------------------------- integration wrapper
def test_integration_step_raw_matches_core():
    rng = np.random.default_rng(11)
    xe, xi, u = rng.normal(size=300), rng.normal(size=300), rng.random(300)
    integ = APGICoreIntegration(**core.OP_V12)
    recs = [integ.step_raw(a, b, u=c) for a, b, c in zip(xe, xi, u)]
    _, logs, _ = core.run_core(xe, xi, u, dict(core.OP_V12))
    assert [r.ignition for r in recs] == [bool(lg["B"]) for lg in logs]
    assert [r.S_t for r in recs] == [lg["S_decided"] for lg in logs]


# ---------------------------------------------------------------- §10.1 prohibited shortcuts
def test_no_prohibited_v11_forms_outside_legacy_module():
    forbidden = re.compile(r"\b(compute_S_t|step_theta|ignition_criterion|run_trial|LAMBDA_THETA_DEFAULT|KAPPA_META_DEFAULT)\b")
    offenders = []
    for path in (ROOT / "src" / "apgi").rglob("*.py"):
        if "legacy_v11" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"def step_theta\(", "", text)  # hierarchical extension's own per-level method
        text = re.sub(r"\.step_theta\(", "", text)
        if forbidden.search(text):
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == []
