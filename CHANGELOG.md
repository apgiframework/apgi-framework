# Changelog

All notable changes to `apgi` are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.2.0] - 2026-12-28

### Release preparation
- The protocol files, registries and status text record OSF Amendment 2 as filed (2026-12-09,
  DOI 10.17605/OSF.IO/YK29G); `.zenodo.json`, `CITATION.cff` and the compatibility matrix cite
  the v1.2 manuscripts record, 10.5281/zenodo.25024109.
- DEV-0012 (automatic Zenodo deposit before certification) and DEV-0013 (1.2.0 changes equations
  under a MINOR version) record two open departures from the repository's own release rules.
- `environment.lock.yml` is relabelled for 1.2.0; its pins are unchanged and pass the test suite.
- `ruff check` passes: import order is fixed in `figures/v1_2/`, whose compact layout and shared
  star imports are exempted in `pyproject.toml`. The figure exports are unchanged.

### Figures
- The current figure release is APGI v1.2, aligned with protocol specification 1.2.0.
  The former `figures/v1_1/` directory is now `figures/v1_2/`; generation, validation,
  CI and documentation use the v1.2 release label.
- Every v1.2 export is built in the pinned figure environment (`figures/requirements-figures.lock`,
  matplotlib 3.10.8, Python 3.11, Linux x86-64), so `figures/reproduce.py` matches it byte for byte.
  The frozen v1.0 published images (`figures/v1_0/output/figure1`–`figure8`) are kept as published.
- `figures/v1_2/style.py` starts from `matplotlib.rcdefaults()` and `figures/reproduce.py` drops
  `MATPLOTLIBRC`, `MPLCONFIGDIR` and `MPLBACKEND`, so no machine-level matplotlibrc (for example
  `text.hinting`) reaches the exports; a failing PNG now reports how it differs.

### SSOT v1.2 §12 and §17 in this repository (DEV-0010, DEV-0011)

#### Added
- `apgi.extensions.multiscale` (`MV-MULTISCALE-EXT-1`, exploratory): EQ-GEO-1, EQ-GRAD-1,
  EQ-PSI-1, EQ-MS-1 … EQ-MS-5, EQ-RESET-2 (G₁-only reset), EQ-PREC-ODE-1 (clamped; never combined
  with EQ-PREC-2), EQ-PSI-SMALL-1, EQ-LOOP-1, EQ-KUR-1/2, the compressed read-out with Ψ, and
  `simulate_multiscale`. Checked against 113 vectors generated from apgi-lean `apgi_ref.py` at
  dd662cc (`fixtures/ssot-v1.2/multiscale-vectors.json`), including an event-for-event replay of
  an apgi-lean Level-1-reset trajectory.
- `apgi.recovery_gate` and `scripts/run_recovery_gate.py`: the apgi-lean full-pipeline recovery
  study (TC-08d–g) ported onto `apgi.core`, the §17 gate (r > 0.85 and median range-scaled error
  < 0.20) and the failed-recovery disposition check. `evidence/runs/AUD-EXEC-01-recovery-gate.json`
  reproduces the apgi-lean report to < 1e-9 and its 15 verdicts; the 10 failing quantities carry
  the author's dispositions (`specifications/recovery/recovery-dispositions.yaml`).
- TC-08a/c (CL-43), TC-08b (CL-44) and TC-08g (CL-45; c₂ × δ_reset) as exact invariance tests.

#### Fixed
- θ_floor: the canonical model accepted any finite floor. `core_params`, `core_step`,
  `APGICoreIntegration`, `simulate` and `threshold_step` now refuse a floor above 0 (SSOT §10.1
  prohibited shortcut); CFG-CORE requires θ_floor = 0 exactly (§8.2).
- CFG-CORE domain checks: θ₀ > θ_floor; ρ_retain, κ_up ∈ [0, 1]; η_θ, δ_reset, δ_ref, c₁, c₂, v₁,
  v₂, g_ACh, g_NE, u_urg, η_pred ≥ 0; η_pred·Π_max < 2 (EQ-PRED-1).

#### Governance
- DEV-0010 and DEV-0011: `remediation_status: implemented_pending_approval`. They stay open until
  an approver is appointed (tests/test_governance.py forbids closing without one).

### APGI v1.2 — Single Source of Truth alignment

`apgi.core` now implements the APGI v1.2 minimal core exactly as the APGI Single
Source of Truth v1.2 (SSOT) §5–§10 specifies it (registry apgi-lean specification
0.7.0). `apgi.core.core_step` matches apgi-lean's `apgi_ref.core_step` bit for bit,
and the 50-digit apgi-lean golden vectors are vendored in `fixtures/ssot-v1.2/`.
Model variant `MV-CORE-SSOT-1` (model_version 1.2.0) replaces `MV-CORE-DISCRETE-1`.

#### Changed (scientific contract)
- Drive: the uncentered Πᵉ·|zᵉ| + Πⁱ_eff·|zⁱ| is replaced by the excess drive
  Πᵉ_rel·(|zᵉ| − m₀) + Πⁱ_rel·(|zⁱ_eff| − m₀), m₀ = √(2/π) (EQ-DRIVE-1). S is now signed
  with stimulus-free mean 0.
- Ignition: per-step Bernoulli(P) and the deterministic P ≥ 0.5 rule are replaced by the
  dt-invariant hazard 1 − exp(−r_max·Bₜ·dt) (EQ-HAZARD-1) and the strict hard limit
  S > θ_eff (EQ-IGN-1). The decision uses the existing S, before accumulation (SSOT §10).
- Threshold: the Euler target form −λ_θ(θ − θ₀) + κ_meta·C − Δ_info·I + η_NE·NE is replaced
  by EQ-ALLO-1 (θ + η_θ[C − V] + δ_reset·B, exact decay with τ_θ = 20 s, floor θ_floor = 0).
  NE enters only the read-out θ_eff = θ·(1 + γ_NE·g_NE) + r(t) + β_5HT − u(t) (EQ-THEFF-1),
  never written back; γ_NE has no default sign (R6).
- Precision: `apgi.precision.OnlinePrecisionChannel` standardizes z from a sliding reference
  window that excludes ε_t, separate from the EMA that yields Π (EQ-STD-1, EQ-EMA-1/2);
  α_EMA = 1 − exp(−dt/T_window); every modulation is clipped.
- Defaults (SSOT §6): dt = 0.01 s, τ_S = 0.3 s, θ₀ = 0.35 AU, Π_min = 0.1, ε_stab = 1e-8,
  δ_reset = 0, γ_NE = 0. `OP_V12` (γ_sig = 7.5, θ₀ = 0.62, r_max = 10 s⁻¹) is the declared
  design operating point (B-13).
- `APGICoreIntegration` runs the v1.2 pipeline: `step(pi_e, z_e, pi_i_baseline, z_i, ...)` and
  `step_raw(x_e, x_i)`; each step is 10 ms; `event_rate`, `clamp_report`, `operating_point`.
- `apgi.parameter_recovery` simulates and fits the v1.2 dynamics (hazard events, reset at
  observed events, exact threshold decay, τ_S in seconds). AUD-EXEC-01 rerun: θ₀ r = 0.90,
  τ_S 0.999, Πⁱ 0.999, β_SM 0.995, γ_sig 0.81 (registered target r > 0.85 not met for γ_sig).
- `apgi.model_variants.map_parameters` maps protocol parameters onto `MV-CORE-SSOT-1` without
  unit conversion (both use seconds); the `step_seconds` argument is removed.
- Registries: parameter registry 0.2.0 (SSOT §6 values; λ_θ, κ_meta, Δ_info, η_NE retired),
  equation registry 0.2.0 (SSOT equation IDs; EQ-1 … EQ-9 retired with successors),
  symbol map 0.2.0, gate table and release manifest on `MV-CORE-SSOT-1`.

#### Added
- `apgi.core`: `drive`, `excess`, `standardize`, `ema_alpha`, `ema_update`,
  `precision_from_variance`, `prec_rel`, `compute_pi_e_eff`, `somatic_marker`, `da_bias`,
  `ne_clamp`, `ne_factor`, `theta_eff`, `threshold_step`, `cost`, `info_value`,
  `hazard_probability`, `sample_ignition`, `sample_trial_window`, `refractory_step`, `urgency`,
  `norm_gains`, `p_hit`, `p_report`, `step_rule`, `operating_point`, `core_state`, `core_step`,
  `run_core`, `simulate`, `CORE_DEFAULTS`, `OP_V12`.
- `tests/test_ssot_v12_core.py`: golden vectors and SSOT §24 checks TC-05, 06, 07, 09–14, 17,
  18 and the §10.1 prohibited-form scan.
- Deviations DEV-0010 (SSOT §12 multiscale not implemented) and DEV-0011 (SSOT §17 recovery
  gate and TC-08 degeneracies not run here).

#### Legacy
- `apgi.legacy_v11` freezes the v1.0/v1.1 equations (`compute_S_t`, `step_theta`,
  `ignition_criterion`, `run_trial`, …) with the v1.1 parameter recovery and hierarchy. It is
  used only by `data/generate_seeds.py`, the v1.0 figure scripts, the v1.1 fixtures and the
  registered Protocol 2 notebook agent. The tracked v1.1 seeds reproduce unchanged (content
  fingerprints verified). Not SSOT v1.2 conformant; do not use for new work.
- DEV-0001 and DEV-0009 are remediated in code and await approval.

### Conformance fixes: non-finite configuration, figures, packaging

#### Fixed
- **Non-finite configuration (TC-13).** 187 of 600 NaN/±inf configuration values were
  accepted silently across 16 entry points (for example a NaN β_5HT suppressed every
  ignition without an error). `apgi.core._resolve_params` now validates every CFG-CORE
  value for `core_params`, `core_state`, `core_step`, `run_core`, `simulate` and
  `APGICoreIntegration`, and requires timescales, γ_sig, r_max, Π̄, Π_min ≤ Π_max, the
  reference windows and ε_stab to be positive. The clamp bounds, m₀ and the NE bound of
  the scalar functions, `OnlinePrecisionChannel`, `APGINormalizer`, the clinical
  thresholds, `generate_synthetic_data`, `LiquidNeuralNetwork` and `HierarchicalLevel`
  reject non-finite values too. `tests/test_nonfinite_config.py` covers all 600 cases.
- **Figure release stale against protocol 1.2.0.** The former `figures/v1_1/validate.py`
  failed on
  the protocol input hashes. The panels also stated v1.1 rules: PRF1 now shows the
  noradrenergic Pred 0.B decision arm, PRF5 and P1F5 the Pred 4.A criterion shift, PRF2
  and P1F5 Pred 1.E at Severity B with Pred 1.G, every protocol panel specification
  1.2.0; captions updated. The series is regenerated, not re-baselined.
- **Figures not reproducible from the committed code.** The exports dated from
  2026-10-15, before the 2026-10-23 editorial pass and the 2026-11-05 generator change,
  and the environment that made them (matplotlib 3.10.8) was recorded nowhere.
  `figures/reproduce.py` rebuilds both series in a temporary mirror: the v1.2 series must
  match byte for byte in the environment pinned by `figures/requirements-figures.lock`;
  all 31 frozen v1.0 scripts must be deterministic (the shared helper no longer stamps a
  PDF creation date). The published v1.0 images are unchanged.
- **Installed wheel lacked the protocol lock and specification bundle.** `setup.py`
  copies protocols/, specifications/, fixtures/, traceability/, gates/, releases/ and
  bundle/SHA256SUMS into `apgi/_bundle`; `MANIFEST.in` carries them in the sdist;
  `default_protocols_dir()` and `default_root()` fall back to the packaged copy.
- **`make figure-1` … `figure-8` called missing scripts.** They now run the v1.0
  protocol scripts (Figure N = Protocol N−1); `make figures` rebuilds and validates the
  v1.2 release; `make figures-check` runs the reproducibility gate.

#### Added
- CI jobs `figures-reproducible` (pinned environment) and `wheel` (build, install
  outside the checkout, load protocols, verify the bundle); the v1.0 smoke step now runs
  the determinism check over all 31 scripts. `reproduce_all.sh` uses the non-destructive
  checker.

#### Still open
- SSOT §12 multiscale architecture (DEV-0010) and the §17 recovery gate (DEV-0011).

### Protocol specification release 1.2.0 — OSF Amendment 2 (breaking)

`protocols/` now holds protocol specification release 1.2.0, byte-identical to the
APGI-Protocols-JSON 1.2.0 build (MANIFEST.json release 1.2.0, prepared 2026-12-03).
It carries OSF Amendment 2 (prepared 2026-11-30; filed on osf.io/yk29g on 2026-12-09,
DOI 10.17605/OSF.IO/YK29G). Every file records `filing_status: filed`; Amendment 2
governs the changed rules from the filing date. The filed files are those deposited in
Zenodo record 10.5281/zenodo.25024109.

#### Changed
- 41 predictions: OSF Table 19's 40 plus **Pred 1.G** (Severity A, no-report neural
  bifurcation). Pred 1.E moves to Severity B. Every prediction carries its Table 15
  severity tier.
- **Pred 0.B** decides on the noradrenergic arm (atomoxetine vs oral placebo, pupil
  manipulation gate); the physostigmine arm is reported (A2.2, R4).
- **Pred 4.A** is a uniform conservative criterion shift Δc with a glucose and
  β-hydroxybutyrate manipulation gate and a sequential Bayes plan (A2.4, R8).
- **Pred 2.C** decides on the median within-seed Kendall τ; the ≥ 75 % leading
  fraction is a summary (A2-E21, A2-E22). Pred 5.A, 5.B and 6.C rules corrected.
- Registered forms carry the A2-E35, A2-E41 and A2-E52 mapping notes to the SSOT v1.2
  core; A2-E52 is proved in apgi-lean (claim CL-47).
- `apgi.protocols.EXPECTED_RELEASE` and `scripts/validate_protocols.py` accept release
  1.2.0 only. The validator is the Amendment 2 build's: it also checks the amendment
  record, the filed-DOI rule, the `amended_by` basis of every changed field, the
  mapping notes and the 41-prediction count.
- Registries, traceability and `bundle/SHA256SUMS` regenerated: Pred 1.G is traced
  (PRED-P01-1G, CLM-0117); every decision-rule hash changes; new observables for the
  atomoxetine arm, the pupil gate, the cardiac control, the 1.G decoder output,
  criterion c and the metabolic gate (Protocol 4 observable IDs shift by one).
- Notebooks follow specification 1.2.0. Protocol 0 simulates the noradrenergic decision
  arm through g_NE in EQ-PREC-SM-1 and reports the cholinergic arm; Protocol 4
  simulates the criterion shift with its sequential plan, generated from a scalar θ
  (SSOT §16.1), which leaves the selective 4.B and 4.C interactions unsupported (R8);
  Protocol 2 applies the amended 2.C rule.

#### Added
- `scripts/set_amendment_doi.py` records the filed Amendment 2 DOI in every protocol
  file and regenerates MANIFEST.json and VALIDATION.json.
- Amendment 2 guard tests (pending amendment without DOI, filed amendment with DOI,
  Pred 1.G membership, required severity, mapping notes).

#### Unchanged
- The synthetic seed datasets stay the v1.1.0 release record
  (`data/seeds/seed_manifest.json`, protocol specification 1.1.0).

### APGI-VAL-SPEC-1.2 conformance tooling

APGI-VAL-SPEC-1.2 conformance tooling for apgi-framework (A03); change record
`docs/validation/change-records/CR-0001.md`. Nothing here is approved: every
governance role reads "Not appointed" and the component is **not certified**.

#### Added
- `specifications/`: parameter/state/signal registry with stable IDs, kinds, units, provenance
  category and scope layer (κ registered as uncalibrated, thermodynamic, `must_not_alias` γ_sig;
  θ₀ and θₜ separate); equation, observable and decision-rule registries (rule SHA-256);
  model-variant declarations; canonical L0–L4 hierarchy; notation map; claim register
  (CLM-nnnn); contract compatibility policy; draft Application Validation Profile; deviations,
  risks, roles and source register.
- `fixtures/`: independent 60-digit decimal golden fixtures (1,000 vectors, sign fixture 1.41,
  strict-boundary ±ulp cases, must-raise invalid configurations, half-step study, stored noise
  draws). Status: provisional, unapproved.
- `traceability/`: prediction ↔ equation ↔ code ↔ protocol ↔ evidence crosswalk (40 predictions).
- `gates/`: gate table with schema; generated exposable-field allow-list.
- `bundle/SHA256SUMS` and `apgi.spec_bundle.verify_bundle` (consumers verify before use);
  `releases/release-manifest.schema.json` and `scripts/build_release_manifest.py`.
- `apgi.protocols`: lock-verified, all-or-nothing, immutable protocol loader with audit events;
  notebooks and the v1.1 figure generator verify the lock before reading definitions.
- `apgi.quantities` (`Precision × Precision` and `PEM × PEM` raise), `apgi.hierarchy_levels`,
  `apgi.model_variants` (labelled variants, explicit protocol→core parameter mapping),
  `apgi.registration` (deviation flags, exploratory labels), `apgi.core.ignition_decision_strict`
  and `apgi.core.MODEL_FORMULATION`, `apgi.datasets.dataset_provenance`.
- Scripts: notation and terminology scans, independent scipy power reproduction,
  environment/repeat-run record, recovery evidence, OpenTimestamps anchoring helper.
- CI gates: protocol lock, fixtures, specification checksums, gate-table schema, scans, power,
  reproducibility record, release manifest, and a macOS ARM64 reproducibility job.

#### Changed
- Core equations reject NaN/±inf, negative precisions or rates, non-positive timescales and
  `rho_retain` outside [0, 1] with `ValueError`; valid clamping is unchanged and every valid input
  gives the same value as before.
- `KAPPA_ATP_PER_BIT_DEFAULT` → `KAPPA_ATP_PER_BIT_ILLUSTRATIVE` (κ has no default).
- `ClinicalReport` carries `epistemic_status="speculative"` and `claim_id="CLM-0009"`; the
  docstring no longer calls the cut points calibrated.
- `make_sample_doc_groups` is documented as the exploratory three-group variant (not Protocol 7).
- Hierarchical extension comments say "Level n" so they no longer collide with canonical L0–L4.
- `recover_parameters` raises on a non-finite objective instead of returning estimates.
- `reproduce_all.sh` uses the release-aware validator (no longer schema-checks `MANIFEST.json`),
  defaults to regenerate-and-verify seeds, and checks the lock, bundle, registries and fixtures.
- `apgi-fetch` refuses to download while the seed datasets are not deposited, and a placeholder
  checksum no longer counts as verified.
- The release workflow reuses the full CI workflow before building, and attaches a release manifest.
- The macOS ARM64 reproducibility job is opt-in (`ENABLE_MACOS_CI`) and never blocks a release.

#### Known open items
- See `specifications/governance/deviations.yaml` (DEV-0001 to DEV-0009) and
  `docs/validation/task-status.yaml`.

## [1.1.0] - 2026-10-22

- `figures/` reorganized into symmetric version folders (all moves via `git mv`, history kept):
  `common/utils.py` (shared 1.0 helpers); `v1_0/` (frozen 1.0 series) with `protocols/` — the eight
  protocol scripts renamed by protocol, `generate_figureN.py` → `pK_<protocol>.py` (K = N − 1),
  outputs still `v1_0/output/figureN.*` — plus `paper1/`–`paper4/`; `v1_1/source/` → `v1_1/archive/`.
  New `figures/README.md` gives the layout, build order and the full 1.0 → 1.1 mapping.
  `v1_1/MANIFEST.json`, `index.html`, `generate.py` and `validate.py` point at the new 1.0 paths
  (31 baseline checksums unchanged; `validate.py` passes). CI and `reproduce_all.sh` run
  `figures/v1_1/validate.py` before the 1.0 smoke tests; `pypdf` joins the `[dev]` extras. README,
  CONTRIBUTING, coverage omits, `tests/test_figures_utils.py` and the seed-manifest consumers
  follow the new paths.
- `notebooks/` — all eight protocol notebooks rebuilt for protocol specification v1.1.0. Design counts and
  decision thresholds are now loaded from `protocols/*.json` (each notebook asserts `version == "1.1.0"`).
  Every prediction is classified CONFIRMED / FALSIFIED / INDETERMINATE under the v1.1 rule that a failure to
  confirm is not falsification. Each notebook carries a v1.0 → v1.1 change table. Legacy `KAPPA = 100`,
  `ALPHA = 0.3` and `BETA = 0.7` defaults are removed (κ is `null`, uncalibrated).
  Cohort sizes now follow v1.1: P0 N = 115 + independent N ≥ 30; P1 62/59/48; P3 40/36; P4 64/55/48 across
  two sites; P5 52/44/36; P6 20/12; P7 80 patients + 30 controls.
  New analyses: P0 proxy-gate reclassification; P1 Weibull Pred 1.E and sequential BF monitoring;
  P2 seven-architecture IGT agents with deterministic seeds; P5 Pred 5.E ROPE equivalence; P6 AC1
  five-sample estimator recovery; P7 primary Pred 7.G random-intercept LRT with whole-site bootstrap and a
  noncentral-F cross-check of the registered power table.
- `notebooks/quick_start.ipynb` — adds a v1.1 parameter-registry cell that checks the library defaults
  (θ₀, γ_sig, β_SM) against the registered ranges.
- `README.md` — notebook table updated to the actual file names and v1.1 prediction ranges.
- `data/seeds/seed_manifest.json` (new, tracked) — release 1.1.0 record of the nine seed datasets:
  SHA-256 and size of each `.npz`/`.csv`, the derived sub-seed, the protocol it illustrates, the
  figure scripts that read it, and its alignment with the v1.1.0 participants block. Five datasets
  keep their v1.0 simulated designs (`sim0`, `sim2`, `sim6`, `sim7`, `sim8`); `sim5` matches v1.1;
  `sim1`, `sim3` and `sim4` simulate no cohort. The manifest also records the generating
  environment. Written by `data/generate_seeds.py` on a full run, or rebuilt with `--manifest`.
- `data/generate_seeds.py` — `_save()` no longer passes `allow_pickle=True` to
  `np.savez_compressed`: NumPy < 2.1 stored it as a stray `allow_pickle` array in every archive,
  so the file bytes depended on the NumPy version. `--verify` now compares against
  `data/checksums.sha256` and exits 1 on mismatch (it previously only printed digests).
  `--dataset` accepts comma-separated prefixes and also limits `--verify`. `--verify` falls back to
  a per-array content fingerprint stored in the manifest (exact hashes for integer, boolean and text
  arrays; sum, sum of squares, min, max and non-finite count for floats, compared at a relative
  tolerance of 1e-9), so a dataset regenerated on another platform verifies even though its
  compressed bytes differ. `--manifest` also rewrites `data/checksums.sha256` and the `apgi-fetch`
  registry from the local files.
- `data/checksums.sha256`, `src/apgi/scripts/fetch_data.py` — file digests now come from the
  Binder reference stack (Python 3.11, NumPy 1.26.4, SciPy 1.13.0, linux-x86_64). The previous
  digests were produced on macOS arm64 and still reproduce there: `.npz` archives are
  zlib-compressed, and macOS and Linux link different zlib builds, so identical arrays give
  different file bytes. Array contents are the same on both platforms apart from last-bit
  floating-point differences (≤ 4e-15). Before depositing to Zenodo, run
  `python data/generate_seeds.py --manifest` on the machine whose files are uploaded so the
  checksums and `apgi-fetch` registry match those exact files. The Zenodo v1.0 record holds no seed
  files, so `apgi-fetch` downloads cannot succeed until the datasets are deposited.
- `binder/postBuild` (new) — regenerates `data/seeds/` at image build time (all datasets except
  `sim2`, whose ~2 h MLE sweep exceeds a Binder build and has no consumer) and checks it against
  `data/checksums.sha256`. `binder/environment.yml` adds `h5py`.
- `.gitignore` — ignores `data/seeds/*` but tracks `data/seeds/seed_manifest.json`.
- `tests/test_seed_manifest.py` (new) — checks that the manifest, `data/checksums.sha256` and the
  `apgi-fetch` registry agree, that sub-seeds follow `MASTER_SEED`, and that the recorded generator
  hash matches `data/generate_seeds.py`.
- `pyproject.toml`, `zenodo.json`, `CITATION.cff` — version 1.1.0. The project name is unified as
  *Allostatic Precision-Gated Ignition*. `zenodo.json` now describes the generator for all nine seed datasets (sim0–sim8; not yet deposited), and `CITATION.cff` lists the v1.1 and v1.0 document records as identifiers.
- `README.md` — fixes the "Precission" typo; the Data section now explains local seed regeneration and
  the manifest, since the seed files are not yet on Zenodo; BibTeX gains `version = {1.1.0}`.
- `zenodo.json` renamed to `.zenodo.json`, the filename Zenodo's GitHub integration reads; `release.yml` creates the GitHub Release only after the PyPI upload succeeds and posts only the tagged version's notes; protocol provenance refreshed to the October 22, 2026 source documents.

---

## [1.0.0] - 2026-08-24

- Project identifiers finalized across all documentation and metadata: Zenodo archive DOI
  `10.5281/zenodo.21632264`, OSF project `https://osf.io/t5hcq`, code repository
  `https://github.com/apgiframework/apgi-framework`, author ORCID `0009-0005-0328-2896`.
  Replaces the `XXXXXXX` placeholders in `README.md`, `CITATION.cff`, `zenodo.json`,
  `pyproject.toml`, `CONTRIBUTING.md`, `DATA_DICTIONARY.md`, `data/generate_seeds.py`,
  `src/apgi/scripts/fetch_data.py`, all eight `protocols/protocol_*.json` (`osf_url` and
  `preregistration.url`), and the `$id` in `protocols/schemas/protocol.schema.json`.
  The arXiv ID and the per-site IRB protocol numbers remain placeholders pending assignment.
- `CITATION.cff` — adds top-level `url` (OSF project) and an `identifiers` block listing the
  Zenodo DOI and OSF project; removes the obsolete "replace after Zenodo deposition" comments.
- `README.md` — adds a Project links table, OSF and ORCID badges, ORCID in the manuscript
  byline, and an ORCID/OSF `note` field in the BibTeX entry.
- `src/apgi/scripts/fetch_data.py` — corrects the stale SHA-256 for `sim5_doc_biomarker` in
  the DATASETS registry (`bd8bfca7…` → `1788cc8b…`) so it agrees with `data/checksums.sha256`
  and with the digest `data/generate_seeds.py` reproduces; `apgi-fetch --verify` previously
  reported a false mismatch for that one dataset.
- `src/apgi/datasets.py` — `make_sample_session()` and `make_sample_doc_groups()` inline toy
  datasets; no Zenodo download required; exposed as `apgi.datasets` in `__all__`.
- `DATA_DICTIONARY.md` — full variable codebook for all six `.npz` archives (shape,
  dtype, units, equation symbol); includes R/MATLAB/Julia loading examples.
- CSV summaries alongside every `.npz` — six `.csv` files emitted by `data/generate_seeds.py`
  for R/MATLAB/Julia readers who cannot load `.npz` natively.
- `environment.lock.yml` — exact-version conda lock file for bit-for-bit reproducibility on
  macOS arm64; regenerate with `conda-lock` for other platforms.
- `binder/environment.yml` — Binder configuration enabling in-browser notebook execution.
- Binder and Google Colab launch badges in `README.md`.
- `protocol_0_hep_proxy_validation.json` listed in README protocol table.
- `src/apgi/scripts/fetch_data.py` — adds `--verify` flag (SHA-256 check of cached files
  without re-downloading; exits non-zero on mismatch); adds `sim5` and `sim6` to DATASETS
  registry with real checksums; size hints shown in `--list` output.
- `src/apgi/parameter_recovery.py` — `recover_parameters()` now returns `converged` (bool)
  from `scipy` optimizer `success` flag; `run_recovery_simulation()` propagates it.
- `data/generate_seeds.py` — sim2 convergence criterion now uses actual optimizer success
  flags instead of hardcoded `noise_sd = 0.05`; size annotations added to dataset catalog
  docstring; all six generators emit companion CSV summaries.
- `.github/workflows/test.yml` — validates all 7 notebooks (was 3); adds ruff lint step and
  mypy type-check step.
- `pyproject.toml` — adds `ruff>=0.4.0` and `mypy>=1.10.0` to `[dev]` extras; adds
  `[tool.ruff]` and `[tool.ruff.lint]` configuration.
- `CONTRIBUTING.md` — documents locked environment, `conda-lock` regeneration, and
  `apgi-fetch --verify` usage.
- `reproduce_all.sh` — runs `apgi-fetch --verify` after Zenodo download; mentions
  `environment.lock.yml`.
- `CHANGELOG.md` — removed a duplicated early-release section.
- `data/generate_seeds.py` — canonical synthetic seed generator for all six `.npz` datasets
  (sim1–sim6). Derives every sub-RNG from `MASTER_SEED = 2025`; self-describing metadata
  is stored inside each archive. Outputs SHA-256 digests for Zenodo deposition.
- `CITATION.cff` — machine-readable citation (CFF 1.2.0); enables GitHub’s “Cite this repository” button and is read by Zenodo’s GitHub integration.
- `reproduce_all.sh` — single-command reproducibility entry point: fetch data → unit tests →
  protocol validation → all 8 figures → analysis scripts.
- `CONTRIBUTING.md` — contributor guidelines covering environment setup, testing, branch
  naming, protocol additions, and figure conventions.
- `zenodo.json` — Zenodo deposit metadata (title, creators, keywords, license, related
  identifiers) ready for upload to `https://zenodo.org/deposit/new`.
- `sim5_doc_biomarker.npz`, `sim6_bifurcation.npz` seed datasets (two new datasets beyond
  the original four).
- Notebook CI validation via `pytest --nbval-lax` in `.github/workflows/test.yml`.
- `pyproject.toml` version `0.1.0` → `0.2.0`; Development Status `3 - Alpha` → `4 - Beta`.
- `environment.yml` adds `nbformat`, `ipykernel`, and `nbval` so notebooks execute in the
  conda environment without additional installs.
- `CITATION.cff` version updated to `0.2.0`; ORCID placeholder annotated with registration
  link for indexing in OpenAlex, Semantic Scholar, and Europe PMC.
- `data/checksums.sha256` updated with real SHA-256 digests for sim1, sim3–sim6; sim2
  digest to be added after the 1,000-run MLE job completes.
- `.gitignore` updated: `data/seeds/` excluded (upload to Zenodo instead); old blanket
  `data/*.npz` rule removed.
- `sim6_bifurcation` LNN parameters retuned so that this illustrative synthetic dataset exhibits the registered criterion (AC1 increase n ≥ 20/25, CSD ratio ≥ 1.2). This is post-hoc calibration of demonstration data and carries no evidential weight for Prediction 6.C.
- `src/apgi/core.py` — renamed from `apgi_core.py` for cleaner import paths.
- `src/apgi/normalizer.py` — `APGINormalizer` for z-score / min-max normalization across sessions.
- `src/apgi/integration.py` — `APGICoreIntegration` stateful session integrator.
- `src/apgi/clinical.py` — `EnhancedClinicalInterpreter` with four-level consciousness scale.
- `src/apgi/extensions/` namespace — Paper 2 (`LiquidNeuralNetwork`) and Paper 3 (`APGIHierarchy`) moved here to avoid polluting the core install.
- `protocols/schemas/protocol.schema.json` — JSON Schema for experimental protocol files; CI validates all `protocols/*.json` against it.
- `figures/utils.py` — shared APGI Neural Glow palette, `despine`, `save_figure`, `annotate_pearson_r`, and other helpers used by all figure scripts.
- `notebooks/quick_start.ipynb` — end-to-end demo of core equations, `APGICoreIntegration`, and signal normalization.
- `scripts/fetch_data.py` — root-level shim for `apgi-fetch` CLI entry point.
- `tests/conftest.py` — shared fixtures (`rng`, `sample_S_t`, `fitted_normalizer`).
- `tests/test_normalizer.py` — full coverage of `APGINormalizer`.
- `tests/test_integration.py` — `APGICoreIntegration` tests including somatic modulation validation.
- `data/checksums.sha256` — integrity manifest for Zenodo downloads.
- `.github/workflows/release.yml` — automated PyPI publish and GitHub Release on version tags; publishing the release triggers Zenodo’s GitHub integration, which archives the source.
- `CHANGELOG.md` — this file.
- Initial release: core APGI equations (`compute_S_t`, `compute_theta_t`, `compute_pi_i_eff`, `ignition_criterion`, `run_trial`, `update_theta`).
- `LiquidNeuralNetwork` continuous-time reservoir (Paper 2).
- `APGIHierarchy` five-level hierarchical architecture (Paper 3).
- `parameter_recovery` module with MLE-based recovery simulation (Appendix A.4).
- Experimental protocols: `protocol_1_cardiac_phase.json`, `protocol_2_tms_insula.json`.
- GitHub Actions CI (`test.yml`) covering Python 3.11 and 3.12.
- `src/apgi/__init__.py` now exposes an explicit `__all__` listing only the stable public API; extension classes are excluded from the top-level namespace.
- `figures/generate_figure1.py` and `generate_figure2.py` updated to import from `figures.utils` and `apgi.core`.
- `data/fetch_data.py` promoted to `src/apgi/scripts/fetch_data.py` (registered as `apgi-fetch` CLI entry point in `pyproject.toml`).
- `pyproject.toml` adds `jsonschema>=4.0` to core dependencies.
