# APGI Framework

The reference Python implementation of **Allostatic Precision-Gated Ignition (APGI) v1.2**, a computational model of when a signal crosses into conscious access, together with the pre-registered protocols, figures and seed data that accompany the APGI paper series.

[![CI](https://github.com/apgiframework/apgi-framework/actions/workflows/test.yml/badge.svg)](https://github.com/apgiframework/apgi-framework/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21632263.svg)](https://doi.org/10.5281/zenodo.21632263)
[![OSF](https://img.shields.io/badge/OSF-t5hcq-1284c5.svg)](https://osf.io/t5hcq)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0005--0328--2896-a6ce39.svg)](https://orcid.org/0009-0005-0328-2896)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/apgiframework/apgi-framework/HEAD?labpath=notebooks%2Fquick_start.ipynb)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/apgiframework/apgi-framework/blob/main/notebooks/quick_start.ipynb)

[Paper](#citation) · [Specification](#validation-and-limitations) · [Quickstart](#quickstart) · [Documentation](docs/validation/README.md) · [Archive](https://doi.org/10.5281/zenodo.21632263)

![APGI access schematic: precision-weighted prediction errors are centered, accumulated and compared with an allostatic threshold](figures/v1_1/output/GA.png)

*APGI access schematic (graphical abstract, figure series 1.1). Independently referenced prediction errors are weighted by relative effective gains, centered as excess magnitudes and integrated over time; the access gate compares the accumulated state with the effective allostatic threshold. A model schematic, not empirical evidence.*

## What this repository does

APGI proposes that a signal reaches conscious access when its precision-weighted surprise, accumulated over time, crosses a threshold that the body itself keeps adjusting. This repository turns that proposal into code that can be run, tested and checked against the specification.

- **Implements the model.** `apgi.core` implements the APGI v1.2 minimal core exactly as the APGI Single Source of Truth v1.2 (SSOT §5–§10; registry apgi-lean specification 0.7.0) specifies it, including the canonical 15-step pipeline. The full equation list is under [Model equations](#model-equations-ssot-v12).
- **Carries the pre-registered protocols.** `protocols/` holds the eight machine-readable protocol specifications (41 predictions) registered on OSF, locked by SHA-256.
- **Reproduces the figures.** `figures/` rebuilds every figure of the paper series, byte for byte, from committed code.
- **Generates the synthetic data.** `data/generate_seeds.py` regenerates the nine seed datasets deterministically.

It is the companion code release for the paper series:

- **Paper 1**: core APGI equations; EEG interoceptive gating, insular causal neuromodulation (tFUS/dTMS), active-inference simulations, DoC biomarkers, fMRI anticipation and iEEG ignition-dynamics protocols
- **Paper 2**: Liquid Neural Network extension (`apgi.extensions.liquid_network`)
- **Paper 3**: five-level hierarchical architecture (`apgi.extensions.hierarchical`)
- **Paper 4**: three-tier epistemic architecture (no code; scoring tables are in the release)

## Status and scope

| Item | Current state |
| :--- | :--- |
| Library | **1.2.0** (released 4 December 2026): APGI v1.2, SSOT v1.2, model variant `MV-CORE-SSOT-1` |
| Protocol specifications | **1.2.0**, carrying OSF Amendment 2 |
| OSF registration | [osf.io/yk29g](https://osf.io/yk29g): base registration 24 August 2026; Amendment 1, 22 October 2026; **Amendment 2 (framework version 1.2), filed 9 December 2026** before any data collection for the protocols it changes |
| Validation status | **Not certified** (APGI-VAL-SPEC-1.2 component A03; no governance role appointed) |
| Data | Synthetic only; no participant data have been collected |
| Manuscript | Submitted for publication |

Amendment 2 is now part of the registration, so its wording governs every rule it changes; the base registration and Amendment 1 stay locked. One repository step remains: the protocol JSON files still record `filing_status: pending` and `doi: null`. Record the filing with `python scripts/set_amendment_doi.py protocols --doi <DOI> --filed 2026-12-09`, then rerun `make specs`.

**In scope:** the v1.2 core, its conformance against the apgi-lean golden vectors, the protocol specifications, figure and seed reproduction. **Out of scope:** empirical evidence for APGI. A passing test or a matching golden vector is a statement about the code, never evidence for the theory (SSOT §2.3). The v1.0/v1.1 equations survive only in `apgi.legacy_v11`, to reproduce published v1.0/v1.1 results.

### Releases and records

| Resource | Location |
| :--- | :--- |
| Code repository | <https://github.com/apgiframework/apgi-framework> |
| OSF project (pre-registrations, Amendment 2 document) | <https://osf.io/t5hcq> |
| OSF registration | [osf.io/yk29g](https://osf.io/yk29g) · DOI [10.17605/OSF.IO/YK29G](https://doi.org/10.17605/OSF.IO/YK29G) |
| Zenodo, manuscripts and protocols, **all versions** (resolves to the latest) | [10.5281/zenodo.21632263](https://doi.org/10.5281/zenodo.21632263) |
| Zenodo, manuscripts and protocols, release v1.1 | [10.5281/zenodo.23551315](https://doi.org/10.5281/zenodo.23551315) |
| Zenodo, manuscripts and protocol battery, release v1.0 | [10.5281/zenodo.21632264](https://doi.org/10.5281/zenodo.21632264) |
| Zenodo, code archive, all versions | [10.5281/zenodo.22085074](https://doi.org/10.5281/zenodo.22085074) |
| Author ORCID | <https://orcid.org/0009-0005-0328-2896> |

## Highlights

- **Bit-exact against the specification.** `apgi.core.core_step` matches the apgi-lean reference implementation bit for bit, and is checked against 50-digit golden vectors.
- **dt-invariant ignition.** Events are drawn from a hazard, 1 − exp(−r_max·Bₜ·dt), so results do not depend on the step size.
- **Signed excess drive.** Surprise is centered on m₀ = √(2/π), so the stimulus-free drive has mean 0 and does not ignite by accumulation alone.
- **Read-out-only threshold.** Neuromodulatory and urgency terms enter θ_eff but are never written back into the allostatic threshold θ.
- **Locked protocols.** `apgi.protocols.load_protocols()` refuses altered definitions; every Amendment 2 edit keeps its 1.1.0 text and names its basis.
- **Byte-identical figures.** CI rebuilds both figure series and requires every 1.1 export to match the committed bytes.
- **Explicit gaps.** Open deviations are recorded in [`specifications/governance/deviations.yaml`](specifications/governance/deviations.yaml), not hidden.

## Quickstart

### Install

```bash
git clone https://github.com/apgiframework/apgi-framework.git
cd apgi-framework
pip install -e ".[dev]"
```

For HPC or clean-machine replication, use Conda:

```bash
conda env create -f environment.yml
conda activate apgi
pip install -e ".[dev]"
```

The Paper 2 LNN extension requires PyTorch:

```bash
pip install -e ".[lnn]"
```

A built wheel (`python -m build`) carries the protocol lock and the specification bundle in `apgi/_bundle`, so `apgi.protocols.load_protocols()` and `apgi.spec_bundle.verify_bundle()` work in an installed package as in a checkout. `APGI_PROTOCOLS_DIR` and `APGI_SPEC_ROOT` still override both.

### Run the core

```python
import apgi
from apgi.core import OP_V12

# Core equations (SSOT v1.2)
pi_i_eff = apgi.compute_pi_i_eff(pi_i_baseline=1.0, beta_sm=0.6, M_hat=0.5)   # EQ-PREC-SM-1
S_inst   = apgi.drive(1.2, 1.6, pi_i_eff, 1.1)                                   # EQ-DRIVE-1 (Π̄ = 1)
B_t      = apgi.ignition_probability(S_inst, OP_V12["theta0"], OP_V12["gamma_sig"])  # EQ-IGN-2
p_event  = apgi.hazard_probability(B_t, OP_V12["r_max"], dt=0.01)               # EQ-HAZARD-1
theta_1  = apgi.threshold_step(0.62, C=0.4, V=0.1, fired=True, theta_0=0.62,
                               eta_theta=0.01, delta_reset=0.05)                 # EQ-ALLO-1
print(apgi.operating_point(**OP_V12))   # γ_sig·θ₀, soft floor σ(−γ_sig·θ₀), stimulus-free rate

# The full pipeline from raw observations, seeded
out = apgi.simulate(3000, params=OP_V12, seed=0)
print(out["event_rate"], out["clamp_report"])
```

`OP_V12` (γ_sig = 7.5, θ₀ = 0.62 AU, r_max = 10 s⁻¹) is the declared design operating point for runs reported as model predictions. Time is in seconds; one step is dt = 10 ms.

### Stateful session

```python
from apgi.integration import APGICoreIntegration
import apgi

# Built-in sample data — no Zenodo download required
session = apgi.datasets.make_sample_session(n_trials=200, seed=0)

integ = APGICoreIntegration(**apgi.OP_V12, beta_sm=0.6, seed=0)   # one step = 10 ms
integ.run_sequence(session["pi_e"], session["z_e"], session["pi_i"], session["z_i"])
print(f"Events per second: {integ.event_rate():.3f}", integ.operating_point())
# The sample session keeps the v1.1 input ranges, whose |z| sit mostly below m₀ = √(2/π):
# under the v1.2 excess drive (EQ-DRIVE-1) that is a negative drive, so events are rare.
# integ.step_raw(x_e, x_i) runs all 15 pipeline steps from raw observations
```

### Paper 2 / 3 extensions (not loaded by default)

```python
from apgi.extensions.liquid_network import LiquidNeuralNetwork
from apgi.extensions.hierarchical  import APGIHierarchy
```

### Notebooks

Interactive walkthroughs are in `notebooks/` (`jupyter lab notebooks/`, or the Binder and Colab badges above). The protocol notebooks follow protocol specification **1.2.0** (OSF Amendment 2). They read design counts and decision thresholds directly from `protocols/*.json`, and they classify each prediction as CONFIRMED, FALSIFIED or INDETERMINATE; failing to confirm is not falsification. All data are synthetic.

Amendment 2 keeps the registered §1.5 forms for fitting and maps them to the SSOT v1.2 core (A2-E35, A2-E41, A2-E52), so the Protocol 2 agent keeps its registered threshold through `apgi.legacy_v11` (DEV-0008). The Protocol 0 notebook simulates the noradrenergic Pred 0.B decision arm and reports the physostigmine arm; the Protocol 4 notebook simulates the re-registered Pred 4.A criterion shift with its sequential plan.

| Notebook | Content |
| :--- | :--- |
| `quick_start.ipynb` | SSOT v1.2 core equations, OP-V12, protocol parameter registry check, `APGICoreIntegration`, signal normalization |
| `protocol0_hep_proxy_validation.ipynb` | Protocol 0 — HEP proxy validation and downstream proxy gate (Pred 0.A–0.C) |
| `protocol1_cardiac_eeg.ipynb` | Protocol 1 — Cardiac-EEG: attention × cardiac phase, IA moderation, Weibull steepness (Pred 1.A–1.F) |
| `protocol2_somatic_agent_sim.ipynb` | Protocol 2 — Somatic-AgentSim: seven IGT architectures under the volatility schedule (Pred 2.A–2.G) |
| `protocol3_anticipation_fmri.ipynb` | Protocol 3 — Anticipation-fMRI: vmPFC→aINS vs vmPFC→pIC dissociation (Pred 3.A–3.D) |
| `protocol4_metabolic_crossover.ipynb` | Protocol 4 — Metabolic-state crossover: four sessions, signed 15% d′ margin (Pred 4.A–4.C) |
| `protocol5_insula_tms.ipynb` | Protocol 5 — Causal neuromodulation: aINS tFUS/dTMS vs matched sham, ROPE equivalence (Pred 5.A–5.E) |
| `protocol6_ignition_ieeg.ipynb` | Protocol 6 — Ignition-iEEG: fixed-contrast bimodality, dwell, AC1 estimator check (Pred 6.A–6.E) |
| `protocol7_doc_biomarker.ipynb` | Protocol 7 — DoC biomarkers: primary Pred 7.G HEP→CRS-R LRT, joint HEP+PCI (Pred 7.A–7.G) |

## Reproducibility

### Everything in one command

Regenerate the seed data locally and rebuild all figures from it:

```bash
bash reproduce_all.sh --local
```

### Tests

```bash
pytest tests/ -v
```

The suite covers the SSOT v1.2 core against the 50-digit apgi-lean golden vectors and the SSOT §24 conformance checks (`tests/test_ssot_v12_core.py`), the frozen v1.1 equations against their fixtures, the normalizer, integration, clinical interpreter, parameter recovery, LNN, bifurcation analysis, five-level hierarchy, protocol validation, and the seed-manifest release record.

### Figures

The **APGI 1.1 figure review series** is in [`figures/v1_1/`](figures/v1_1/README.md), with a [side-by-side comparison](figures/v1_1/index.html), revised captions, provenance and a complete mapping of all 31 legacy figures plus one new composite. Generate its 32 PNG/PDF/SVG sets with:

```bash
python3 figures/v1_1/generate.py
python3 figures/v1_1/validate.py
```

The series follows protocol specification 1.2.0. `python3 figures/reproduce.py` (also `make figures-check` and the CI job `figures-reproducible`) rebuilds both series in a temporary mirror, requires every 1.1 export to match the committed bytes, and requires the 31 frozen 1.0 scripts to be deterministic. Byte-identical 1.1 rebuilds need the pinned figure environment:

```bash
python3.11 -m venv .venv-figures && . .venv-figures/bin/activate
pip install -r figures/requirements-figures.lock && pip install --no-deps -e .
python3 figures/reproduce.py
```

Two quantitative panels (parameter recovery and sensitivity/robustness) still await verified 1.1 analysis outputs; their current replacements describe the required analyses.

The following commands reproduce the frozen **1.0** protocol figures in `figures/v1_0/`, not the 1.1 review series. Run `validate.py` first: it checks the committed 1.0 images that these scripts overwrite.

```bash
python figures/v1_0/protocols/p0_hep_proxy.py            # Figure 1 — Protocol 0: HEP proxy validation (Pred 0.A–0.C)
python figures/v1_0/protocols/p1_cardiac_eeg.py          # Figure 2 — Protocol 1: Cardiac-EEG trial timeline
python figures/v1_0/protocols/p2_somatic_agent_sim.py    # Figure 3 — Protocol 2: somatic-marker agent advantage
python figures/v1_0/protocols/p3_anticipation_fmri.py    # Figure 4 — Protocol 3: vmPFC–insula anticipatory coupling
python figures/v1_0/protocols/p4_metabolic_crossover.py  # Figure 5 — Protocol 4: allostatic threshold modulation
python figures/v1_0/protocols/p5_causal_tms.py           # Figure 6 — Protocol 5: causal PCI/HEP dissociation
python figures/v1_0/protocols/p6_ignition_ieeg.py        # Figure 7 — Protocol 6: iEEG bimodality + AC1 slowing
python figures/v1_0/protocols/p7_doc_biomarker.py        # Figure 8 — Protocol 7: joint PCI–HEP model (N=110)
```

Scripts are named by protocol (`pK_…`); their outputs keep the published numbering, Figure N ↔ Protocol (N−1), matching the captions in the OSF preregistration, and land in `figures/v1_0/output/figureN.{pdf,png}`. The per-paper 1.0 figures are in `figures/v1_0/paper1/`–`paper4/`. See [`figures/README.md`](figures/README.md) for the layout and the 1.0 → 1.1 mapping.

### Seed data

The nine synthetic seed datasets (`sim0`–`sim8`) are not yet deposited on Zenodo; the Zenodo records hold the manuscripts, protocols and companion documents. Regenerate the datasets locally and check them against the release checksums:

```bash
python data/generate_seeds.py                    # all nine datasets → data/seeds/ (sim2 takes ~2 h)
python data/generate_seeds.py --dataset sim0,sim5
python data/generate_seeds.py --verify           # compare with data/checksums.sha256
```

Once the datasets are deposited, `apgi-fetch` (`--list`, `--dataset NAME`, `--verify`) downloads them instead. Binder builds `data/seeds/` automatically (`binder/postBuild`, all datasets except `sim2`).

Checksums are recorded in [`data/checksums.sha256`](data/checksums.sha256); the release record [`data/seeds/seed_manifest.json`](data/seeds/seed_manifest.json) adds each dataset's seed, consumers, generating environment and alignment with protocol specification v1.1.0. The seeds are the v1.1.0 release record: `data/generate_seeds.py` builds them with the frozen `apgi.legacy_v11` equations so they stay reproducible. Under SSOT v1.2 §10.1, a result computed from them needs a versioned v1.2 rerun before it is cited as a model prediction. Full variable codebook: [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md). Sample-size justifications: [`POWER_ANALYSIS.md`](POWER_ANALYSIS.md).

The LNN trajectory dataset (`sim3_liquid_network`) is also written as `sim3_liquid_network.h5` (HDF5, gzip-compressed) for direct use in MNE-Python, NWB tools, MATLAB (`h5read`) and Julia (`HDF5.jl`):

```matlab
states = h5read('sim3_liquid_network.h5', '/data/states');  % (100, 500, 20) — MATLAB and Julia reverse HDF5 dimension order relative to h5py
```

```julia
using HDF5
fid = h5open("sim3_liquid_network.h5", "r")
states = read(fid["data/states"])
close(fid)
```

## Repository map

```text
apgi-framework/
├── src/apgi/              # pip-installable library
│   ├── core.py            # SSOT v1.2 minimal core and 15-step pipeline
│   ├── legacy_v11/        # frozen v1.1 equations (reproduction of published results only)
│   ├── normalizer.py      # APGINormalizer
│   ├── integration.py     # APGICoreIntegration (stateful session)
│   ├── clinical.py        # EnhancedClinicalInterpreter
│   ├── parameter_recovery.py
│   └── extensions/        # optional
│       ├── liquid_network.py
│       └── hierarchical.py
├── protocols/             # pre-registered experimental protocols (SHA-256 lock: MANIFEST.json)
│   ├── schemas/           # JSON Schema validation
│   └── *.json
├── specifications/        # registries, model variants, notation, claims, profile, governance
├── fixtures/              # independent golden fixtures (decimal reference) + generator
├── traceability/          # prediction ↔ equation ↔ code ↔ protocol ↔ evidence
├── gates/                 # gate table + generated exposable-field allow-list
├── releases/              # release-manifest schema, compatibility matrix
├── bundle/SHA256SUMS      # checksums of the specification bundle
├── docs/validation/       # APGI-VAL-SPEC-1.2 plan, release procedure, change records, task status
├── tests/                 # pytest suite
├── notebooks/             # worked examples
├── figures/               # see figures/README.md
│   ├── common/            # shared helpers (utils.py)
│   ├── v1_0/              # frozen 1.0 figures: protocols/, paper1–4/, output/
│   └── v1_1/              # current 1.1 review series (generate.py, validate.py, output/)
├── scripts/               # standalone CLI helpers
├── data/                  # local data cache + seed datasets
│   ├── seeds/             # .npz + .csv + .h5 (sim3) seed files (generated, not committed)
│   │   └── seed_manifest.json  # tracked v1.1.0 release record of the seed files
│   ├── generate_seeds.py  # deterministic seed generator (fixed MASTER_SEED)
│   └── checksums.sha256
├── DATA_DICTIONARY.md     # full variable codebook for all seed datasets
└── POWER_ANALYSIS.md      # sample-size and power justifications
```

### Experimental protocols

The eight protocol specifications are protocol release `1.2.0`, built from release 1.1.0 by OSF Amendment 2 (filed 9 December 2026). They contain 41 prediction records: OSF Table 19's 40 plus Pred 1.G. Every changed field keeps its 1.1.0 text under `v1_1_text` and names its basis under `amended_by`; [`protocols/AMENDMENT-2-TRACE.json`](protocols/AMENDMENT-2-TRACE.json) lists each edit. Source conflicts and pending analysis locks are documented in [`protocols/CHANGELOG.md`](protocols/CHANGELOG.md).

| File | Paradigm | Predictions |
| :--- | :--- | :--- |
| `protocol_0_hep_proxy_validation.json` | HEP proxy validation | 0.A–C |
| `protocol_1_cardiac_eeg.json` | Cardiac EEG | 1.A–G |
| `protocol_2_somatic_agent_sim.json` | Somatic agent simulation | 2.A–G |
| `protocol_3_anticipation_fmri.json` | Anticipation fMRI | 3.A–D |
| `protocol_4_metabolic_crossover.json` | Metabolic crossover | 4.A–C |
| `protocol_5_causal_tms.json` | Causal stimulation | 5.A–E |
| `protocol_6_ignition_ieeg.json` | Ignition iEEG | 6.A–E |
| `protocol_7_doc_biomarker.json` | DoC biomarkers | 7.A–G |

CI validates the schema, date/URI formats, release membership, cross-field consistency, report and SHA-256 manifest:

```bash
python3 scripts/validate_protocols.py
python3 -m pytest tests/test_validate_protocols.py
```

An external release folder can be supplied as the first argument. Add `--source-dir /path/to/FINAL` to verify the source-document hashes. After intentional edits, `--refresh-metadata` regenerates `VALIDATION.json` and `MANIFEST.json` only after the protocol checks pass. Normal validation never rewrites files. JSON validation does not establish empirical validation or study readiness.

## How this relates to the other APGI repositories

| Repository | Role | Relation to this repository |
| :--- | :--- | :--- |
| [apgi-lean](https://github.com/apgiframework/apgi-lean) | Specification authority: SSOT registry (specification 0.7.0), reference implementation `apgi_ref.py`, Lean proofs | Upstream. The golden vectors, multiscale vectors and recovery design here are vendored from it at commit `dd662cc`; `core_step` must match its reference bit for bit |
| **apgi-framework** (this repository) | Reference Python implementation, protocol specifications, figures, seed data | Validation component A03 (scientific definitions and fixtures) |
| [apgi-api](https://github.com/apgiframework/apgi-api) | Contract schemas v1 (trial-event, acquisition, model-result, validation-verdict, provenance) | Downstream consumer; contract ranges not yet confirmed (AUD-SPEC-CONFIRM-08) |
| [apgi-validation](https://github.com/apgiframework/apgi-validation) | Other APGI-VAL-SPEC-1.2 component | Compatibility not yet inspected (INT-002 blocked) |
| [apgi-implementation](https://github.com/apgiframework/apgi-implementation) | Other APGI-VAL-SPEC-1.2 component | Compatibility not yet inspected (INT-002 blocked) |
| [apgi-system](https://github.com/apgiframework/apgi-system), [apgi-research](https://github.com/apgiframework/apgi-research) | Related APGI codebases with their own parameter classes | Reconciliation of their `APGIParameters` classes with this registry is pending |

Consumers should verify the specification bundle before use:

```python
from apgi.protocols import load_protocols      # refuses altered definitions (REP-001)
from apgi.spec_bundle import verify_bundle     # consumers verify checksums before use
protocols = load_protocols()
verify_bundle()
```

The compatibility matrix is in [`releases/compatibility-matrix.yaml`](releases/compatibility-matrix.yaml).

## Validation and limitations

This repository is component **A03** of the APGI validation specification APGI-VAL-SPEC-1.2. Its status is **not certified**: no governance role has been appointed, and the fixtures and registries are provisional drafts awaiting scientific approval. See [`docs/validation/README.md`](docs/validation/README.md) for the full map.

```bash
make validate-all   # every gate CI runs
make specs          # regenerate fixtures, registries, traceability and bundle checksums
```

### Model equations (SSOT v1.2)

Time is in seconds and one step is dt = 10 ms.

| ID | Formula | Meaning |
| :--- | :--- | :--- |
| EQ-PREC-SM-1 | Πⁱ_eff = clip[g_NE·Πⁱ_baseline·exp(β_SM·M̂(c,a)), Π_min, Π_max] | Effective interoceptive precision (somatic-marker gain) |
| EQ-DRIVE-1 | S_inst = Πᵉ_rel·(\|zᵉ\| − m₀) + Πⁱ_rel·(\|zⁱ_eff\| − m₀), m₀ = √(2/π) | Precision-weighted excess drive (signed, stimulus-free mean 0) |
| EQ-LEAK-1 | S ← (1 − λ)·S + λ·S_inst, λ = 1 − exp(−dt/τ_S) | Accumulated excess surprise (τ_S = 0.3 s) |
| EQ-THEFF-1 | θ_eff = θ·(1 + γ_NE·g_NE) + r(t) + β_5HT − u(t) | Comparison threshold: a read-out, never written back to θ |
| EQ-IGN-2, EQ-HAZARD-1 | Bₜ = σ(γ_sig·[Sₜ − θ_eff]); P(B = 1) = 1 − exp(−r_max·Bₜ·dt) | Propensity and dt-invariant hazard sampling |
| EQ-ALLO-1 | θ ← max(θ_floor, θ₀ + (θ + η_θ[C − V] + δ_reset·B − θ₀)·e^(−dt/τ_θ)) | Allostatic threshold with exact decay (θ₀ = 0.35 AU, τ_θ = 20 s) |

`core_step` runs the canonical 15-step pipeline of SSOT §10.

### SSOT v1.2 conformance

| Item | Where |
| :--- | :--- |
| Authority | APGI Single Source of Truth v1.2 (SSOT); registry apgi-lean specification 0.7.0 |
| Model variant | `MV-CORE-SSOT-1` model_version 1.2.0 (CFG-CORE; CFG-CORE-R with δ_ref > 0) |
| Reference implementation | apgi-lean `verification/python/apgi_ref.py`; `apgi.core.core_step` matches it bit for bit |
| Golden vectors | `fixtures/ssot-v1.2/golden-vectors.json` (vendored, 50-digit mpmath, sha256 in `PROVENANCE.json`) |
| Conformance tests | `tests/test_ssot_v12_core.py` (TC-05, 06, 07, 09–14, 17, 18; §10.1 prohibited forms) |
| Registries | `specifications/model/parameter-registry.yaml`, `equations.yaml` (SSOT equation IDs) |
| Legacy | `apgi.legacy_v11` and `MV-CORE-DISCRETE-1` (deprecated): v1.0/v1.1 reproduction only |
| θ floor | θ_floor = 0 is enforced: `core_params`, `core_step`, `APGICoreIntegration` and `threshold_step` refuse a positive floor (SSOT §8.2, §10.1) |
| Multiscale (§12) | `apgi.extensions.multiscale`, `MV-MULTISCALE-EXT-1` (exploratory); 113 apgi-lean vectors in `fixtures/ssot-v1.2/multiscale-vectors.json`; `tests/test_multiscale.py` |
| Recovery gate (§17, TC-08) | `apgi.recovery_gate`, `scripts/run_recovery_gate.py` → `evidence/runs/AUD-EXEC-01-recovery-gate.json`; dispositions in `specifications/recovery/`; `tests/test_recovery_gate.py` |
| Open gaps | DEV-0008 (registered reduced form not implemented; Amendment 2 DOI not yet recorded in the protocol files); DEV-0010 and DEV-0011 remediated in code, awaiting an appointed approver |

### Known limitations

- **No empirical evidence.** A passing test or a matching golden vector is a statement about the code, never empirical evidence for APGI (SSOT §2.3). All data in this repository are synthetic.
- **Not certified.** Every result here is self-attested until a governance approver is appointed; open defects and deviations are listed in [`specifications/governance/deviations.yaml`](specifications/governance/deviations.yaml).
- **Seeds predate v1.2.** The seed datasets are built with `apgi.legacy_v11`; results computed from them need a versioned v1.2 rerun before they are cited as model predictions.
- **Pending figure panels.** Parameter-recovery and sensitivity/robustness panels in the 1.1 figure series are analysis-design placeholders, not results.
- **Sample-session inputs.** The built-in sample session keeps v1.1 input ranges; under the v1.2 excess drive it produces few events by design.
- **Multiscale extension is exploratory.** Its L2–L4 timescales are unmeasured (SSOT §12.1).

## Citation

If you use this code, please cite both the software release and the companion manuscript.

> **Pesochin, D.** ([0009-0005-0328-2896](https://orcid.org/0009-0005-0328-2896)) **(2026).** Thresholds Make Consciousness Selective: Allostatic Precision-Gated Ignition via Predictive Processing and Interoceptive Integration. *Manuscript submitted for publication.*

```bibtex
@software{apgi_framework_2026,
  author  = {Pesochin, Dimitry},
  title   = {Allostatic Precision-Gated Ignition (APGI): Simulation and Analysis Codebase},
  year    = {2026},
  version = {1.2.0},
  url     = {https://github.com/apgiframework/apgi-framework},
  note    = {ORCID: 0009-0005-0328-2896. Preregistration: https://doi.org/10.17605/OSF.IO/YK29G}
}
```

Machine-readable citation metadata is in [`CITATION.cff`](CITATION.cff).

## License

Code: MIT — see [LICENSE](LICENSE). Manuscripts, protocols and data: CC BY 4.0.
