"""An installed wheel has no repository: the protocol lock and the specification
bundle must then come from the copy setup.py places in ``apgi/_bundle``."""

import pathlib
import shutil

import apgi.protocols as protocols
import apgi.spec_bundle as spec_bundle

REPO = pathlib.Path(__file__).resolve().parents[1]


def _fake_install(tmp_path):
    """Lay out site-packages/apgi with the bundle exactly as setup.py builds it."""
    pkg = tmp_path / "site-packages" / "apgi"
    for name in spec_bundle.BUNDLE_DIRS:
        shutil.copytree(REPO / name, pkg / "_bundle" / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (pkg / "_bundle" / "bundle").mkdir(parents=True)
    shutil.copy2(REPO / "bundle" / "SHA256SUMS", pkg / "_bundle" / "bundle" / "SHA256SUMS")
    return pkg


def test_repository_checkout_uses_repository_files(monkeypatch):
    monkeypatch.delenv("APGI_PROTOCOLS_DIR", raising=False)
    monkeypatch.delenv("APGI_SPEC_ROOT", raising=False)
    assert protocols.default_protocols_dir() == REPO / "protocols"
    assert spec_bundle.default_root() == REPO


def test_installed_wheel_falls_back_to_packaged_bundle(tmp_path, monkeypatch):
    pkg = _fake_install(tmp_path)
    monkeypatch.delenv("APGI_PROTOCOLS_DIR", raising=False)
    monkeypatch.delenv("APGI_SPEC_ROOT", raising=False)
    monkeypatch.setattr(protocols, "__file__", str(pkg / "protocols.py"))
    monkeypatch.setattr(spec_bundle, "__file__", str(pkg / "spec_bundle.py"))
    assert protocols.default_protocols_dir() == pkg / "_bundle" / "protocols"
    assert spec_bundle.default_root() == pkg / "_bundle"
    loaded = protocols.load_protocols()
    assert sum(len(d["sub_predictions"]) for d in loaded.values()) == 41
    assert spec_bundle.verify_bundle()["file_count"] > 0


def test_build_hook_copies_every_bundle_directory():
    text = (REPO / "setup.py").read_text(encoding="utf-8")
    for name in spec_bundle.BUNDLE_DIRS:
        assert f'"{name}"' in text
    manifest_in = (REPO / "MANIFEST.in").read_text(encoding="utf-8")
    for name in spec_bundle.BUNDLE_DIRS:
        assert f"graft {name}" in manifest_in
    assert "include bundle/SHA256SUMS" in manifest_in
