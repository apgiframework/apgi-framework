"""SSOT v1.2 domain of the CFG-CORE configuration (§6, §8.2, §10.1, EQ-PRED-1).

θ_floor = 0 in the canonical model: a floor above 0 is a prohibited shortcut (§10.1), so
core_params, core_step, APGICoreIntegration and threshold_step all refuse one.
"""

import pytest

from apgi import core
from apgi.integration import APGICoreIntegration


@pytest.mark.parametrize("floor", [0.1, 0.25, 1e-12])
def test_positive_theta_floor_is_refused(floor):
    with pytest.raises(ValueError, match="10.1"):
        core.core_params(theta_floor=floor)
    with pytest.raises(ValueError, match="10.1"):
        core.core_step(core.core_state(), 0.0, 0.0, {"theta_floor": floor})
    with pytest.raises(ValueError, match="10.1"):
        APGICoreIntegration(theta_floor=floor)
    with pytest.raises(ValueError, match="10.1"):
        core.threshold_step(0.35, 0.0, 0.0, False, theta_floor=floor)
    with pytest.raises(ValueError, match="10.1"):
        core.simulate(10, {"theta_floor": floor})


def test_negative_theta_floor_is_not_cfg_core():
    with pytest.raises(ValueError, match="theta_floor"):
        core.core_params(theta_floor=-0.1)


@pytest.mark.parametrize("bad", [
    {"theta0": 0.0}, {"rho_retain": 1.2}, {"rho_retain": -0.1}, {"kappa_up": 1.5},
    {"eta_theta": -1e-3}, {"delta_reset": -0.01}, {"delta_ref": -0.1}, {"c1": -0.1}, {"v2": -0.1},
    {"g_ne": -1.0}, {"u_urg": -0.2}, {"eta_pred_e": 0.25}, {"eta_pred_i": -0.1},
])
def test_out_of_domain_parameters_are_refused(bad):
    with pytest.raises(ValueError):
        core.core_params(**bad)


def test_floor_binding_is_reported_at_the_zero_floor():
    """SSOT §8.2: every step on which the floor binds is reported (θ_floor = 0)."""
    p = core.core_params(eta_theta=1.0, v1=5.0)
    _, logs, rep = core.run_core([3.0] * 50, [0.0] * 50, [1.0] * 50, p)
    assert rep["theta_floor_fraction"] > 0.0
    assert all(lg["theta_decided"] >= 0.0 for lg in logs)
