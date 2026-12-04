"""Tiny in-memory sample datasets for quick exploration without Zenodo downloads.

These functions require only numpy and the core apgi package — no external data.

Examples
--------
>>> import apgi
>>> from apgi.core import OP_V12
>>> session = apgi.datasets.make_sample_session()
>>> integ = apgi.APGICoreIntegration(**OP_V12, seed=0)
>>> records = integ.run_sequence(session["pi_e"], session["z_e"], session["pi_i"], session["z_i"])
>>> len(records)
50
"""

from __future__ import annotations

import hashlib
from importlib.metadata import PackageNotFoundError, version

import numpy as np

_SOURCES = {
    "make_sample_session": {
        "model_variant": "none (inputs only)",
        "description": (
            "Independent uniform draws of APGI inputs (no model run). The z ranges are "
            "the v1.1 sample ranges, mostly below m0 = sqrt(2/pi), so under the v1.2 "
            "excess drive (EQ-DRIVE-1) they give a negative drive."
        ),
        "analysis_label": "exploratory",
    },
    "make_sample_doc_groups": {
        "model_variant": "MV-SAMPLE-DOC-1",
        "description": (
            "Illustrative three-group DoC generator on the SSOT v1.2 pipeline "
            "(excess drive, hazard sampling, exact threshold decay). Not the registered "
            "four-group Protocol 7 (APGI-P07) design."
        ),
        "analysis_label": "exploratory",
    },
}


def dataset_provenance(name: str, data: dict[str, np.ndarray], **params: object) -> dict:
    """Return DAT-004 provenance for an in-memory sample dataset.

    Records source (generator function), version (package version and model
    variant), checksum (SHA-256 over keys, dtypes, shapes and bytes in key
    order), licence (package licence, MIT) and processing history (the
    parameters, including the seed, that regenerate the arrays exactly).

    Raises:
        KeyError: if *name* is not a known sample generator.
    """
    if name not in _SOURCES:
        raise KeyError(f"unknown sample dataset generator {name!r}")
    digest = hashlib.sha256()
    for key in sorted(data):
        array = np.ascontiguousarray(data[key])
        digest.update(f"{key}|{array.dtype.str}|{array.shape}|".encode())
        digest.update(array.tobytes())
    try:
        pkg_version = version("apgi-framework")
    except PackageNotFoundError:  # pragma: no cover - source checkout
        pkg_version = "0.0.0+dev"
    return {
        "source": f"apgi.datasets.{name}",
        "version": pkg_version,
        "checksum": {"algorithm": "sha256", "value": digest.hexdigest()},
        "license": "MIT",
        "history": [{"step": "generate", "function": f"apgi.datasets.{name}", "params": dict(params)}],
        **_SOURCES[name],
    }


def make_sample_session(n_trials: int = 50, seed: int = 0) -> dict[str, np.ndarray]:
    """Return biologically-plausible APGI trial arrays for quick exploration.

    Parameter ranges match the distributions used in the canonical archived
    seed datasets (generated separately by ``data/generate_seeds.py`` under
    ``MASTER_SEED=2025``), but this function draws its own independent
    samples from *seed* — it does not reproduce the archived datasets
    bit-for-bit. No file download required.

    Args:
        n_trials: Number of trials to generate.
        seed: RNG seed for reproducibility (independent of MASTER_SEED).

    Returns:
        dict with keys: pi_e, z_e, pi_i, z_i, C_metabolic, V_information.
        Each value is a 1-D float64 array of length *n_trials*.
    """
    rng = np.random.default_rng(seed)
    return {
        "pi_e": rng.uniform(0.8, 1.5, n_trials),
        "z_e": rng.uniform(0.2, 1.0, n_trials),
        "pi_i": rng.uniform(0.5, 1.5, n_trials),
        "z_i": rng.uniform(0.1, 0.8, n_trials),
        "C_metabolic": rng.uniform(0.5, 2.0, n_trials),
        "V_information": rng.uniform(0.1, 1.0, n_trials),
    }


def make_sample_doc_groups(
    n_per_group: int = 20, n_trials: int = 60, seed: int = 0
) -> dict[str, np.ndarray]:
    """Return a small illustrative DoC dataset (VS/UWS, MCS, Controls).

    Model variant MV-SAMPLE-DOC-1 (exploratory, AUD-DATA-02), run on the SSOT
    v1.2 core: each "trial" is one 10 ms step of
    :class:`apgi.integration.APGICoreIntegration` at the declared operating
    point OP-V12, with stimulus-evoked standardized errors
    z ~ N(1.5, 1) (exteroceptive) and N(1.0, 1) (interoceptive), so the mean
    excess |z| − m₀ is positive. This generator is NOT the registered
    Protocol 7 (APGI-P07) design: Protocol 7 registers four groups (VS/UWS,
    MCS, EMCS, healthy controls) whereas this example has three, and the group
    precisions are illustrative, not registered quantities. Results carry no
    confirmatory weight; use :func:`dataset_provenance` to attach the
    exploratory label and checksum.

    Args:
        n_per_group: Subjects per diagnostic group.
        n_trials: Steps per subject.
        seed: RNG seed.

    Returns:
        dict with keys: group_labels (str), group_codes (int),
        subject_id (int), S_t (float, signed), ignition (bool).
    """
    from apgi.core import BETA_SM_DEFAULT, OP_V12
    from apgi.integration import APGICoreIntegration

    rng = np.random.default_rng(seed)

    group_cfg = {
        "VS_UWS": {"pi_i": 0.30, "pi_e": 0.40, "code": 0},
        "MCS": {"pi_i": 0.80, "pi_e": 0.85, "code": 1},
        "Controls": {"pi_i": 1.20, "pi_e": 1.30, "code": 2},
    }

    groups, codes, subj_ids = [], [], []
    S_t_all, ign_all = [], []
    sid = 0
    for group, cfg in group_cfg.items():
        for _ in range(n_per_group):
            pi_i_s = max(0.1, rng.normal(cfg["pi_i"], cfg["pi_i"] * 0.15))
            pi_e_s = max(0.1, rng.normal(cfg["pi_e"], cfg["pi_e"] * 0.10))
            z_e = rng.normal(1.5, 1.0, n_trials)
            z_i = rng.normal(1.0, 1.0, n_trials)
            M_hat = rng.uniform(0.0, 0.5, n_trials)
            integ = APGICoreIntegration(**OP_V12, beta_sm=BETA_SM_DEFAULT)
            for t in range(n_trials):
                rec = integ.step(pi_e_s, float(z_e[t]), pi_i_s, float(z_i[t]),
                                 M_hat=float(M_hat[t]), rng=rng)
                groups.append(group)
                codes.append(cfg["code"])
                subj_ids.append(sid)
                S_t_all.append(rec.S_t)
                ign_all.append(rec.ignition)
            sid += 1

    return {
        "group_labels": np.array(groups),
        "group_codes": np.array(codes, dtype=np.int32),
        "subject_id": np.array(subj_ids, dtype=np.int32),
        "S_t": np.array(S_t_all, dtype=np.float64),
        "ignition": np.array(ign_all, dtype=bool),
    }
