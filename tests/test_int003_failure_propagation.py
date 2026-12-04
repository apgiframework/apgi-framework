"""INT-003: upstream failures propagate as defined errors, never as silent defaults."""

import math
from unittest.mock import patch

import numpy as np
import pytest

from apgi import core, parameter_recovery
from apgi.integration import APGICoreIntegration


def test_recovery_raises_on_non_finite_objective():
    data = parameter_recovery.generate_synthetic_data(20, 0.5, 0.3, 1.0, 0.6, 5.0, seed=1)
    with patch.object(parameter_recovery, "_negative_log_likelihood", return_value=math.nan):
        with pytest.raises(RuntimeError, match="non-finite"):
            parameter_recovery.recover_parameters(data, n_restarts=1)


def test_integration_propagates_invalid_input():
    integ = APGICoreIntegration()
    with pytest.raises(ValueError):
        integ.step(pi_e=1.0, z_e=float("nan"), pi_i_baseline=1.0, z_i=0.5)
    assert integ._records == []  # no partial record appended


def test_nan_never_becomes_a_probability():
    with pytest.raises(ValueError):
        core.ignition_probability(np.nan, 0.5)


@pytest.mark.parametrize("bad", [{"M_hat": float("nan")}, {"C_t": float("inf")}, {"V_t": float("nan")},
                                 {"u": float("nan")}])
def test_rejected_step_leaves_session_state_unchanged(bad):
    """PRO-002: an input rejected late in the step must not leave a partial record."""
    integ = APGICoreIntegration(theta0=0.6)
    integ.step(1.0, 1.0, 1.0, 1.0)
    snapshot = (len(integ._records), dict(integ._state))
    with pytest.raises(ValueError):
        integ.step(1.0, 1.0, 1.0, 1.0, **bad)
    assert (len(integ._records), dict(integ._state)) == snapshot


def test_raw_step_rejection_leaves_state_unchanged():
    integ = APGICoreIntegration()
    integ.step_raw(0.3, -0.2)
    snapshot = integ.state
    with pytest.raises(ValueError):
        integ.step_raw(float("inf"), 0.0)
    assert integ.state == snapshot and len(integ.records) == 1
