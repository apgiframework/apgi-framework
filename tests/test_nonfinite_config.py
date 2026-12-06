"""TC-13: a NaN or ±inf configuration value is rejected before any result is produced.

Every numeric configuration value of each public entry point is set, one at a
time, to NaN, +inf and −inf. The call (and a short run where there is one) must
raise; returning normally is a silent acceptance.
"""

import inspect

import numpy as np
import pytest

import apgi.core as core
from apgi import parameter_recovery as pr
from apgi.clinical import EnhancedClinicalInterpreter
from apgi.extensions.hierarchical import HierarchicalLevel
from apgi.extensions.liquid_network import LiquidNeuralNetwork
from apgi.integration import APGICoreIntegration
from apgi.normalizer import APGINormalizer
from apgi.precision import OnlinePrecisionChannel

BAD = [float("nan"), float("inf"), float("-inf")]
CORE_KEYS = [k for k, v in core.CORE_DEFAULTS.items() if isinstance(v, (int, float)) and not isinstance(v, bool)]


def _run_integration(**kwargs):
    it = APGICoreIntegration(seed=1, **kwargs)
    for _ in range(20):
        it.step(1.0, 1.2, 1.0, 0.9)


def _run_channel(**kwargs):
    ch = OnlinePrecisionChannel(**kwargs)
    for e in np.random.default_rng(0).normal(size=30):
        ch.update(float(e))


RECOVERY_BASE = {"n_trials": 30, "theta_0_true": 0.4, "tau_S_true": 0.3, "pi_i_true": 1.0,
                 "beta_sm_true": 0.5, "gamma_sig_true": 5.0}
LEVEL_KEYS = [k for k, p in inspect.signature(HierarchicalLevel).parameters.items() if isinstance(p.default, float)]
CLINICAL_KEYS = list(EnhancedClinicalInterpreter().thresholds)

CASES = (
    [(f"simulate[{k}]", lambda v, k=k: core.simulate(50, {k: v}, seed=1)) for k in CORE_KEYS]
    + [(f"core_params[{k}]", lambda v, k=k: core.core_params(**{k: v})) for k in CORE_KEYS]
    + [(f"APGICoreIntegration[{k}]", lambda v, k=k: _run_integration(**{k: v})) for k in CORE_KEYS + ["beta_sm", "M_hat"]]
    + [(f"OnlinePrecisionChannel[{k}]", lambda v, k=k: _run_channel(**{k: v}))
       for k in ("dt", "window", "eps_stab", "alpha_ema")]
    + [("APGINormalizer[epsilon]", lambda v: APGINormalizer(epsilon=v).fit_transform(np.arange(10.0)))]
    + [(f"EnhancedClinicalInterpreter[{k}]",
        lambda v, k=k: EnhancedClinicalInterpreter(thresholds={**EnhancedClinicalInterpreter().thresholds, k: v}))
       for k in CLINICAL_KEYS]
    + [(f"generate_synthetic_data[{k}]", lambda v, k=k: pr.generate_synthetic_data(**{**RECOVERY_BASE, k: v}))
       for k in [*RECOVERY_BASE, "noise_sd"] if k != "n_trials"]
    + [(f"LiquidNeuralNetwork[{k}]", lambda v, k=k: LiquidNeuralNetwork(3, 20, 2, **{k: v}))
       for k in ("tau", "spectral_radius")]
    + [(f"HierarchicalLevel[{k}]", lambda v, k=k: HierarchicalLevel(1, 8, **{k: v})) for k in LEVEL_KEYS]
    + [(f"core.{fn.__name__}[{k}]", lambda v, fn=fn, k=k, base=base: fn(**{**base, k: v}))
       for fn, base, keys in [
           (core.compute_pi_e_eff, {"pi_e": 1.0}, ("lo", "hi")),
           (core.compute_pi_i_eff, {"pi_i_baseline": 1.0, "beta_sm": 0.5, "M_hat": 0.0}, ("lo", "hi")),
           (core.prec_clamp, {"x": 1.0}, ("lo", "hi")),
           (core.precision_from_variance, {"sigma2": 1.0}, ("lo", "hi")),
           (core.drive, {"pi_rel_e": 1.0, "z_e": 1.0, "pi_rel_i": 1.0, "z_i_eff": 1.0}, ("m0",)),
           (core.excess, {"z": 1.0}, ("m0",)),
           (core.ne_clamp, {"gamma_NE": 0.5, "g_NE": 1.0}, ("bound",)),
           (core.ne_factor, {"gamma_NE": 0.5, "g_NE": 1.0}, ("bound",)),
       ] for k in keys]
)


@pytest.mark.parametrize("bad", BAD, ids=["nan", "+inf", "-inf"])
@pytest.mark.parametrize("label,call", CASES, ids=[c[0] for c in CASES])
def test_nonfinite_configuration_is_rejected(label, call, bad):
    with pytest.raises((ValueError, OverflowError)):
        call(bad)


def test_valid_configurations_still_run():
    out = core.simulate(200, core.core_params(**core.OP_V12), seed=3)
    assert np.isfinite(out["S"]).all() and out["operating_point"]["gamma_sig_theta0"] == pytest.approx(4.65)
    _run_integration(**core.OP_V12)
    _run_channel(dt=0.01, window=5.0)
    assert np.isfinite(APGINormalizer().fit_transform(np.arange(10.0))).all()


@pytest.mark.parametrize("name", ["dt", "tau_S", "gamma_sig", "r_max", "eps_stab", "pi_bar_e"])
def test_positive_parameters_reject_zero(name):
    with pytest.raises(ValueError):
        core.core_params(**{name: 0.0})
