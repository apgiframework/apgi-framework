# APGI Framework — Makefile
#
# Reproduces all figures, runs tests, validates protocols, and manages the
# development environment for the APGI paper series.
#
# Quick reference
# ───────────────
#   make install          — install package (runtime deps only)
#   make install-dev      — install package + all dev/lint/notebook deps
#   make reproduce        — full pipeline via reproduce_all.sh (regenerates local seeds)
#   make reproduce-local  — full pipeline using local seeds (no download)
#   make reproduce-gen    — regenerate seeds then run full pipeline
#   make figures          — rebuild the current v1.2 figure release, then validate it
#   make figures-check    — check every figure reproduces (temporary mirror; nothing overwritten)
#   make figure-1 … figure-8  — v1.0 protocol figures (Figure N = Protocol N−1); overwrites published images
#   make analysis         — run bifurcation + somatic-marker analysis scripts
#   make seeds            — regenerate seed datasets from scratch
#   make validate         — validate all protocol JSON files against schema
#   make specs            — regenerate fixtures, registries, traceability, bundle
#   make validate-all     — every APGI-VAL-SPEC-1.2 gate that CI runs
#   make notebooks        — execute and validate all Jupyter notebooks (nbval)
#   make test             — run full pytest suite with coverage
#   make test-fast        — run tests without coverage (faster)
#   make lint             — ruff style check
#   make typecheck        — mypy type check on src/apgi
#   make clean            — remove __pycache__ / .pyc (keeps figure outputs)
#   make clean-outputs    — remove generated analysis-script PDFs and PNGs
#   make clean-all        — clean + clean-outputs

PYTHON       ?= $(if $(wildcard $(CURDIR)/.venv/bin/python),$(CURDIR)/.venv/bin/python,python3)
FIGURES_DIR   = figures
SCRIPTS_DIR   = scripts
DATA_DIR      = data
PROTOCOLS_DIR = protocols
NOTEBOOKS_DIR = notebooks
SCRIPT_OUT    = $(SCRIPTS_DIR)/output

# ─── Phony targets ────────────────────────────────────────────────────────────
.PHONY: install install-dev \
        reproduce reproduce-local reproduce-gen \
        figures figures-check \
        figure-1 figure-2 figure-3 figure-4 \
        figure-5 figure-6 figure-7 figure-8 \
        analysis seeds validate notebooks specs validate-all \
        test test-fast recovery-gate lint typecheck \
        clean clean-outputs clean-all \
        help

# ─── Default target ───────────────────────────────────────────────────────────
.DEFAULT_GOAL := help

help:
	@echo ""
	@echo "APGI Framework — available targets"
	@echo "─────────────────────────────────────────────────────────"
	@echo "  install          Install runtime package"
	@echo "  install-dev      Install package + dev/lint/notebook deps"
	@echo ""
	@echo "  reproduce        Full pipeline (regenerates local seeds)"
	@echo "  reproduce-local  Full pipeline using local seeds"
	@echo "  reproduce-gen    Regenerate seeds then full pipeline"
	@echo ""
	@echo "  figures          Rebuild + validate the v1.2 figure release"
	@echo "  figures-check    Check all figures reproduce (needs figures/requirements-figures.lock)"
	@echo "  figure-1 … figure-8  v1.0 protocol figures (overwrite published images)"
	@echo "  analysis         Bifurcation + somatic-marker scripts"
	@echo "  seeds            Regenerate seed datasets"
	@echo "  validate         Validate protocol JSON files"
	@echo "  notebooks        Execute + validate Jupyter notebooks"
	@echo "  specs            Regenerate fixtures, registries, traceability, bundle"
	@echo "  validate-all     Run every APGI-VAL-SPEC-1.2 CI gate"
	@echo ""
	@echo "  test             Full pytest suite with coverage"
	@echo "  test-fast        pytest without coverage"
	@echo "  recovery-gate    SSOT §17 recovery study -> evidence/runs/AUD-EXEC-01-recovery-gate.json"
	@echo "  lint             ruff style check"
	@echo "  typecheck        mypy type check"
	@echo ""
	@echo "  clean            Remove __pycache__ / .pyc"
	@echo "  clean-outputs    Remove generated PDFs and PNGs"
	@echo "  clean-all        clean + clean-outputs"
	@echo ""

# ─── Installation ─────────────────────────────────────────────────────────────
install:
	$(PYTHON) -m pip install -e .

install-dev:
	$(PYTHON) -m pip install -e ".[dev]"

# ─── Full reproducibility pipeline ────────────────────────────────────────────
reproduce:
	bash reproduce_all.sh

reproduce-local:
	bash reproduce_all.sh --local

reproduce-gen:
	bash reproduce_all.sh --generate

# ─── Figure generation ────────────────────────────────────────────────────────
# The current release is figures/v1_2 (32 figures × PNG/PDF/SVG). Byte-identical
# rebuilds need the environment in figures/requirements-figures.lock.
figures:
	cd $(FIGURES_DIR)/v1_2 && PYTHONPATH="$(CURDIR)/src:$(PYTHONPATH)" $(PYTHON) generate.py
	$(PYTHON) $(FIGURES_DIR)/v1_2/validate.py > /dev/null && echo "v1.2 figure release: valid"

figures-check:
	$(PYTHON) $(FIGURES_DIR)/reproduce.py

# Frozen v1.0 protocol figures, published numbering (figures/README.md).
V10_PROTOCOLS = $(FIGURES_DIR)/v1_0/protocols
figure-1: ; $(PYTHON) $(V10_PROTOCOLS)/p0_hep_proxy.py --no-show
figure-2: ; $(PYTHON) $(V10_PROTOCOLS)/p1_cardiac_eeg.py --no-show
figure-3: ; $(PYTHON) $(V10_PROTOCOLS)/p2_somatic_agent_sim.py --no-show
figure-4: ; $(PYTHON) $(V10_PROTOCOLS)/p3_anticipation_fmri.py --no-show
figure-5: ; $(PYTHON) $(V10_PROTOCOLS)/p4_metabolic_crossover.py --no-show
figure-6: ; $(PYTHON) $(V10_PROTOCOLS)/p5_causal_tms.py --no-show
figure-7: ; $(PYTHON) $(V10_PROTOCOLS)/p6_ignition_ieeg.py --no-show
figure-8: ; $(PYTHON) $(V10_PROTOCOLS)/p7_doc_biomarker.py --no-show

# ─── Analysis scripts ─────────────────────────────────────────────────────────
$(SCRIPT_OUT):
	mkdir -p $(SCRIPT_OUT)

analysis: $(SCRIPT_OUT)
	@echo "Running bifurcation analysis…"
	$(PYTHON) $(SCRIPTS_DIR)/APGI_LNN_Bifurcation_Analysis.py --no-show
	@echo "Running somatic-marker identifiability…"
	$(PYTHON) $(SCRIPTS_DIR)/APGI_Somatic_Marker_Identifiability.py --quiet

# ─── Seed data ────────────────────────────────────────────────────────────────
seeds:
	@echo "Regenerating seed datasets…"
	$(PYTHON) $(DATA_DIR)/generate_seeds.py

# ─── Protocol validation ──────────────────────────────────────────────────────
validate:
	@echo "Validating protocol JSON files…"
	$(PYTHON) $(SCRIPTS_DIR)/validate_protocols.py

# ─── Notebooks ────────────────────────────────────────────────────────────────
notebooks:
	@echo "Executing and validating notebooks…"
	$(PYTHON) -m pytest --nbval $(NOTEBOOKS_DIR)/ -v

# ─── Tests ────────────────────────────────────────────────────────────────────
test:
	$(PYTHON) -m pytest tests/ -v

test-fast:
	$(PYTHON) -m pytest tests/ -v --no-cov

# SSOT §17 recovery study (TC-08d–g, DEV-0011); about 3 min on two cores
recovery-gate:
	$(PYTHON) scripts/run_recovery_gate.py --jobs 2

# ─── Code quality ─────────────────────────────────────────────────────────────
lint:
	$(PYTHON) -m ruff check src/ figures/ scripts/ tests/

typecheck:
	$(PYTHON) -m mypy src/apgi

# ─── Cleaning ─────────────────────────────────────────────────────────────────
clean:
	$(PYTHON) delete_pycache.py --yes --keep-visualizations --keep-reports

clean-outputs:  # committed figure series are never deleted
	rm -f $(SCRIPT_OUT)/*.pdf $(SCRIPT_OUT)/*.png

clean-all: clean clean-outputs

# ─── APGI-VAL-SPEC-1.2 specification bundle and gates ───────────────────────
specs:
	$(PYTHON) -I fixtures/generate_fixtures.py
	$(PYTHON) scripts/build_specifications.py
	$(PYTHON) scripts/build_spec_bundle.py

validate-all:
	PYTHONPATH="$(CURDIR)/src:$(PYTHONPATH)" $(PYTHON) -c "from apgi.protocols import load_protocols; load_protocols(); print('protocol lock verified')"
	$(PYTHON) -I fixtures/generate_fixtures.py --check
	$(PYTHON) scripts/build_specifications.py --check
	$(PYTHON) scripts/build_spec_bundle.py --check
	$(PYTHON) scripts/scan_notation.py
	$(PYTHON) scripts/scan_terminology.py
	$(PYTHON) scripts/verify_power.py
	$(PYTHON) scripts/build_release_manifest.py --out /tmp/apgi-release-manifest.json
	$(PYTHON) -m pytest tests/ -q --no-cov
