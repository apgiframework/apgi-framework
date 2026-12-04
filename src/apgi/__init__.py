"""APGI — Allostatic Precision-Gated Ignition framework."""

from importlib.metadata import PackageNotFoundError, version

from apgi import datasets

try:
    __version__ = version("apgi-framework")
except PackageNotFoundError:
    __version__ = "0.0.0+dev"

from apgi import parameter_recovery
from apgi.clinical import (
    ClinicalReport,
    ConsciousnessLevel,
    EnhancedClinicalInterpreter,
)
from apgi.core import (
    CORE_DEFAULTS,
    OP_V12,
    accumulate_S_t,
    compute_pi_e_eff,
    compute_pi_i_eff,
    core_step,
    drive,
    excess,
    hazard_probability,
    ignition_decision_strict,
    ignition_probability,
    operating_point,
    post_ignition_reset,
    refractory_step,
    run_core,
    sample_ignition,
    simulate,
    theta_eff,
    theta_equilibrium,
    threshold_step,
)
from apgi.integration import APGICoreIntegration, TrialRecord
from apgi.normalizer import APGINormalizer

# Paper 2 / Paper 3 extensions are NOT imported here.
# Use: from apgi.extensions.liquid_network import LiquidNeuralNetwork
#      from apgi.extensions.hierarchical import APGIHierarchy

__all__ = [
    # core equations (SSOT v1.2 §7-§10; v1.1 forms live in apgi.legacy_v11)
    "CORE_DEFAULTS",
    "OP_V12",
    "accumulate_S_t",
    "compute_pi_e_eff",
    "compute_pi_i_eff",
    "core_step",
    "drive",
    "excess",
    "hazard_probability",
    "ignition_decision_strict",
    "ignition_probability",
    "operating_point",
    "post_ignition_reset",
    "refractory_step",
    "run_core",
    "sample_ignition",
    "simulate",
    "theta_eff",
    "theta_equilibrium",
    "threshold_step",
    # session integration
    "APGICoreIntegration",
    "TrialRecord",
    # normalization
    "APGINormalizer",
    # clinical interpretation
    "ConsciousnessLevel",
    "ClinicalReport",
    "EnhancedClinicalInterpreter",
    # parameter recovery sub-module
    "parameter_recovery",
    # inline sample datasets (no download required)
    "datasets",
]
