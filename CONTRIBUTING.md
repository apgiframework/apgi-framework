# Contributing to APGI Framework

Thank you for your interest in contributing. This document covers the minimal
steps to get a working environment, run the tests, and open a pull request.

## Environment setup

```bash
git clone https://github.com/apgiframework/apgi-framework.git
cd apgi-framework

# Option A — pip (any Python 3.11+)
pip install -e ".[dev]"

# Option B — conda with pinned versions (recommended for exact reproducibility)
conda env create -f environment.lock.yml   # exact versions, bit-for-bit
conda activate apgi
pip install -e ".[dev]"

# Option C — conda with loose constraints (easier on new platforms)
conda env create -f environment.yml
conda activate apgi
pip install -e ".[dev]"
```

To regenerate the locked environment after a dependency update:

```bash
conda env export --no-builds > environment.lock.yml   # from an active env
# or cross-platform with conda-lock:
pip install conda-lock
conda-lock -f environment.yml -p linux-64 -p osx-arm64
```

## Running tests

```bash
pytest tests/ -v              # full suite with coverage report
pytest tests/ -k core         # run only core-equation tests
pytest --nbval-lax notebooks/quick_start.ipynb   # validate a notebook
```

All 379 tests must pass before a pull request is merged. Coverage is reported
for `src/apgi/`, `scripts/` and `figures/`; do not let it drop.

## Regenerating seed data

Seed `.npz` files are not committed; `data/seeds/seed_manifest.json` is the tracked
release record of them (digests, sub-seeds, consumers, protocol v1.1.0 alignment, and the
generating environment). To regenerate locally:

```bash
python data/generate_seeds.py           # all nine datasets + CSV summaries + manifest → data/seeds/
python data/generate_seeds.py --dataset sim1_ignition_dynamics   # one dataset
python data/generate_seeds.py --verify  # check local files against the release (exit 1 on mismatch)
python data/generate_seeds.py --manifest  # rewrite checksums, apgi-fetch registry and manifest from local files
```

File digests are bit-identical only on the platform recorded in the manifest: `.npz` files are
zlib-compressed, and macOS and Linux compress identical arrays to different bytes. `--verify`
therefore also accepts a file whose arrays match the manifest's content fingerprint. Before
uploading to Zenodo, run `--manifest` on the machine whose files you upload, so `apgi-fetch` can
check those exact files. Binder runs `binder/postBuild`, which
regenerates `data/seeds/` at image build time.

To verify files already downloaded from Zenodo:

```bash
apgi-fetch --verify               # check all cached files against checksums.sha256
apgi-fetch --verify --dataset sim3_liquid_network   # check one file
```

Upload `data/seeds/*.npz` to Zenodo before updating `src/apgi/scripts/fetch_data.py`.

## Reproducing all figures

```bash
bash reproduce_all.sh           # fetch → test → validate → 8 figures
bash reproduce_all.sh --local   # use locally generated seeds instead of Zenodo
```

## Branch naming

| Type | Pattern | Example |
| :--- | :--- | :--- |
| Feature | `feature/<short-name>` | `feature/add-hep-filter` |
| Bug fix | `fix/<issue-number>-<description>` | `fix/42-theta-update` |
| Protocol | `protocol/<id>-<label>` | `protocol/p07-meg-source` |
| Figure | `figure/<number>-<label>` | `figure/9-parameter-space` |

## Adding a protocol

1. Create `protocols/protocol_N_<name>.json` following the schema in
   `protocols/schemas/protocol.schema.json`.
2. Run schema validation locally: `python -c "import json, jsonschema, pathlib; ..."`
   (see the CI step in `.github/workflows/test.yml` for the full one-liner).
3. Add a matching notebook in `notebooks/` demonstrating the APGI predictions.
4. Register the protocol on OSF and update `osf_url` in the JSON file.

## Adding a figure

New figures belong to the current release in `figures/v1_2/`; `figures/v1_0/` is frozen (see
`figures/README.md`).

1. Add the figure to `figures/v1_2/generate.py` (or a helper module it runs), give it a caption in
   `captions.json`, and, if it replaces a 1.0 figure, map the old path in its `MAPPING`.
2. Run `python3 figures/v1_2/generate.py`, then `python3 figures/v1_2/validate.py` (CI runs the
   validator).
3. Commit the PNG/PDF/SVG exports in `figures/v1_2/output/` together with the refreshed
   `MANIFEST.json`, `VALIDATION.json` and `index.html`, so reviewers can inspect figures without
   running the pipeline.

Only fix bugs in `figures/v1_0/`. Its scripts import shared helpers from `figures.common.utils`,
accept `--no-show` (used by CI), and the protocol scripts run in CI's figure smoke tests.

## Code style

- No formatter is enforced, but match the existing style (snake_case,
  Google-style docstrings, type annotations on all public functions).
- Do not add comments that merely restate what the code does — only add them
  when explaining a non-obvious constraint or equation derivation.
- New public API functions must appear in `src/apgi/__init__.py`'s `__all__`.

## Reporting issues

Open a GitHub issue at <https://github.com/apgiframework/apgi-framework/issues>.
For falsification-criterion failures (a simulation produces results outside
the pre-registered bounds in a protocol JSON), label the issue `falsification`.
