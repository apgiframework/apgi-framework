"""DEV-0010: SSOT v1.2 §12 multiscale extension against the apgi-lean reference twins.

Expected values live in fixtures/ssot-v1.2/multiscale-vectors.json, generated from apgi-lean
verification/python/apgi_ref.py (see make_multiscale_vectors.py); nothing here is computed by the
module under test.
"""

from __future__ import annotations

import json
import math
import pathlib

import numpy as np
import pytest

from apgi.core import M0
from apgi.extensions import multiscale as M

ROOT = pathlib.Path(__file__).resolve().parents[1]
VEC = json.loads((ROOT / "fixtures" / "ssot-v1.2" / "multiscale-vectors.json").read_text(encoding="utf-8"))
FAM = VEC["families"]
TOL = VEC["_provenance"]["tolerance"]


def close(a, b):
    if isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return math.isclose(a, b, rel_tol=TOL["rel"], abs_tol=TOL["abs"])


def test_provenance_is_pinned():
    prov = VEC["_provenance"]
    assert len(prov["source_commit"]) == 40 and len(prov["source_sha256_lf"]) == 64
    assert prov["model_variant"] == "MV-MULTISCALE-EXT-1"


@pytest.mark.parametrize("name, call", [
    ("geo_timescale", lambda a: M.geo_timescale(*a)),
    ("gradient_timescale", lambda a: M.gradient_timescale(*a)),
    ("psi", lambda a: M.psi(*a)),
    ("psi_excess", lambda a: M.psi_excess(*a)),
    ("psi_small", lambda a: M.psi_small(*a)),
    ("prec_ode_rate", lambda a: M.prec_ode_rate(*a)),
    ("loop_gain", lambda a: M.loop_gain(*a)),
    ("ms_drive", lambda a: M.ms_drive(*a)),
    ("ms_global", lambda a: M.ms_global(*a)),
    ("ms_integrated", lambda a: M.ms_integrated(*a)),
    ("ms_level_input", lambda a: M.ms_level_input(*a)),
    ("ms_level_step", lambda a: M.ms_level_step(*a)),
    ("ms_reset_level1", lambda a: M.ms_reset_level1(*a)),
    ("ms_threshold_target", lambda a: M.ms_threshold_target(*a)),
    ("kuramoto_order", lambda a: list(M.kuramoto_order(*a))),
    ("kuramoto_rate", lambda a: M.kuramoto_rate(a[0], a[1], a[2], a[3], a[4], [tuple(x) for x in a[5]])),
])
def test_equation_matches_apgi_lean(name, call):
    for vec in FAM[name]:
        assert close(call(vec["in"]), vec["out"]), (name, vec["in"])


def test_trajectory_reproduces_apgi_lean_level1_reset():
    """EQ-MS-3, EQ-MS-5 and EQ-RESET-2 composed in ms_event_rate order: same events, same S path."""
    v = FAM["trajectory_L1_reset"][0]
    a, want = v["in"], v["out"]
    cfg = M.MultiscaleConfig(dt=a["dt"], taus=a["taus"], theta0=a["theta0"], gamma_sig=a["gamma_sig"],
                             r_max=a["r_max"], rho_retain=a["rho_retain"])
    out = M.simulate_multiscale(np.array(a["z_levels"]), np.array(a["u"]), cfg)
    assert out["B"].tolist() == want["B"] and sum(want["B"]) > 5
    assert close(out["S"].tolist(), want["S"])
    G_final = M.ms_level_step(a["dt"], a["taus"], (M.ms_reset_level1(out["G"][-1], a["rho_retain"])
                                                   if want["B"][-1] else out["G"][-1].tolist()),
                              [M.ms_level_input(z) for z in a["z_levels"][-1]])
    assert close(G_final, want["G_final"])


def test_reset_touches_level_one_only_and_exactly_once():
    """EQ-RESET-2: an event scales G₁ by ρ_retain once; G₂…G₄ unchanged."""
    G = [0.8, 0.4, -0.2, 0.1]
    assert M.ms_reset_level1(G, 0.3) == pytest.approx([0.24, 0.4, -0.2, 0.1])
    rng = np.random.default_rng(3)
    T, L = 400, 4
    z, u = 3.0 * rng.standard_normal((T, L)), rng.random(T)
    taus = [0.1, 0.5, 2.0, 8.0]
    base = M.simulate_multiscale(z, u, M.MultiscaleConfig(taus=taus, rho_retain=1.0))
    reset = M.simulate_multiscale(z, np.where(np.arange(T) == 200, 0.0, 1.0), M.MultiscaleConfig(taus=taus, rho_retain=0.3))
    assert base["events"] > 0 and reset["events"] == 1
    no_event = M.simulate_multiscale(z, np.ones(T), M.MultiscaleConfig(taus=taus, rho_retain=0.3))
    G_before = no_event["G"][201]
    lam = [-math.expm1(-0.01 / t) for t in taus]
    a = [abs(x) - M0 for x in z[200]]
    G_at_200 = no_event["G"][200]
    expect = [(1 - lam[i]) * (0.3 * G_at_200[i] if i == 0 else G_at_200[i]) + lam[i] * a[i] for i in range(L)]
    assert reset["G"][201] == pytest.approx(expect, rel=1e-12, abs=1e-15)
    assert reset["G"][201][1:] == pytest.approx(G_before[1:], rel=1e-12, abs=1e-15)


def test_magnitude_not_direction_drives_level_input():
    """§12.6: opposite-signed errors do not cancel; with α⁺ = α⁻, γ⁺ = γ⁻ Ψ is odd and |Ψ| < max α."""
    for z in (0.3, 1.0, 4.0):
        assert M.ms_level_input(z) == M.ms_level_input(-z)
        assert M.psi(-z, 1.3, 1.3, 0.7, 0.7) == -M.psi(z, 1.3, 1.3, 0.7, 0.7)
        assert abs(M.psi(z, 1.3, 0.9, 0.5, 0.5)) < 1.3
    assert M.ms_level_input(0.0) == pytest.approx(-M0)


def test_threshold_target_is_bounded_and_lowered_in_excitable_phase():
    """EQ-MS-4: bounded in [0.5, 1.5]·θ₀,ℓ; cos φ̄ < 0 lowers the target."""
    assert M.ms_threshold_target(0.4, 10.0, 10.0, 10.0, math.pi) == pytest.approx(0.2)
    assert M.ms_threshold_target(0.4, 10.0, 10.0, 10.0, 0.0) == pytest.approx(0.6)
    assert M.ms_threshold_target(0.4, 0.2, 5.0, 10.0, math.pi) < 0.4


def test_weights_and_step_rule_are_enforced():
    with pytest.raises(ValueError, match="EQ-MS-2"):
        M.ms_global([0.5, 0.6], [1.0, 1.0])
    with pytest.raises(ValueError, match="EQ-MS-2"):
        M.ms_integrated([1.2, -0.2], [1, 1], [1, 1], [0, 0])
    with pytest.raises(ValueError, match="EQ-STEP-1"):
        M.MultiscaleConfig(dt=0.1, taus=[0.5, 5.0]).resolved()
    with pytest.raises(ValueError, match="EQ-STEP-1"):
        M.prec_ode_step(1.0, 0.0, 1.0, 0.0, dt=0.5, tau_pi=1.0, alpha_pi=0, c_down=0, c_up=0, gamma_psi=1)
    with pytest.raises(ValueError):
        M.gradient_timescale(1.2, 0.01, 1.0)
    with pytest.raises(ValueError):
        M.MultiscaleConfig(precision="inverse_variance").resolved()


def test_precision_ode_is_clamped_and_salience_driven():
    """EQ-PREC-ODE-1: |ε| raises Π (opposite of EQ-PREC-2); the clamp holds after every step."""
    lo = M.prec_ode_step(1.0, 0.0, 1.0, 0.0, 0.01, 1.0, alpha_pi=2.0, c_down=0, c_up=0, gamma_psi=1)
    hi = M.prec_ode_step(1.0, 3.0, 1.0, 0.0, 0.01, 1.0, alpha_pi=2.0, c_down=0, c_up=0, gamma_psi=1)
    assert hi > lo
    assert M.prec_ode_step(9.99, 1e6, 10.0, 0.0, 0.01, 1.0, 1.0, 0, 0, 1) == 10.0
    assert M.prec_ode_step(0.1, 0.0, 0.1, -50.0, 0.01, 1.0, 0.0, 0.0, 5.0, 1.0) == 0.1
    rng = np.random.default_rng(5)
    out = M.simulate_multiscale(rng.standard_normal((500, 4)), rng.random(500),
                                M.MultiscaleConfig(precision="ode", alpha_pi=0.5, c_down=0.1, c_up=0.05, gamma_psi=2.0))
    assert np.all((out["pi"] >= 0.1) & (out["pi"] <= 10.0))
    assert out["loop_gain"][0] == pytest.approx(M.loop_gain(0.1, 0.05, M.tau_pi_for_level(6.65), 2.0))


def test_kuramoto_gate_and_phase_reset():
    """EQ-KUR-1/2: Γ = R² ∈ [0, 1]; a single phase gives Γ ≡ 1; the reset is a common rotation."""
    R, G = M.kuramoto_order([0.0, math.pi])
    assert R == pytest.approx(0.0, abs=1e-12) and G == pytest.approx(0.0, abs=1e-12)
    assert M.kuramoto_order([1.3]) == pytest.approx((1.0, 1.0))
    ph = [0.2, 0.5, -0.1, 0.9]
    rot = M.phase_reset(ph)
    assert M.kuramoto_order(rot)[0] == pytest.approx(M.kuramoto_order(ph)[0])
    assert math.atan2(sum(math.sin(p) for p in rot), sum(math.cos(p) for p in rot)) == pytest.approx(0.0, abs=1e-12)
    synced = list(ph)
    for _ in range(2000):
        synced = M.kuramoto_step(synced, [6.0] * 4, K=4.0, dt=0.001)
    assert M.kuramoto_order(synced)[0] > M.kuramoto_order(ph)[0]


def test_compressed_readout_used_when_psi_on():
    assert M.compressed_readout(-1.0) == 0.0 and M.compressed_readout(math.e - 1) == pytest.approx(1.0)
    rng = np.random.default_rng(7)
    z, u = 2.0 * rng.standard_normal((200, 4)), rng.random(200)
    cfg = M.MultiscaleConfig(taus=[0.1, 0.5, 2.0, 8.0], psi_on=True, m_psi=0.3)
    out = M.simulate_multiscale(z, u, cfg)
    assert np.all(out["B_t"] == pytest.approx(1 / (1 + np.exp(-7.5 * (np.log1p(np.maximum(out["S"], 0)) - 0.62)))))


def test_geo_timescales_match_ssot_table():
    """SSOT §12.2 table (k = 133): L1 6.65 s, L2 14.74 min, L3 32.68 h, L4 181.1 days."""
    t = M.level_timescales()
    assert t[0] == pytest.approx(6.65)
    assert t[1] / 60 == pytest.approx(14.74, abs=0.005)
    assert t[2] / 3600 == pytest.approx(32.68, abs=0.005)
    assert t[3] / 86400 == pytest.approx(181.1, abs=0.05)
    assert M.tau_pi_for_level(0.5) == 1.0 and M.tau_pi_for_level(6.65) == pytest.approx(1.0)
