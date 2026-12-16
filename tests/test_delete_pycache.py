from __future__ import annotations

import delete_pycache


def test_cleanup_preserves_virtualenv_by_default(tmp_path):
    cache_dir = tmp_path / "module" / "__pycache__"
    cache_dir.mkdir(parents=True)
    site_packages = tmp_path / ".venv" / "lib" / "python3.15" / "site-packages"
    site_packages.mkdir(parents=True)
    package_file = site_packages / "installed_package.py"
    package_file.write_text("installed = True\n", encoding="utf-8")

    preview = delete_pycache.preview_deletions(str(tmp_path))
    stats = delete_pycache.delete_temporary_items(str(tmp_path), verbose=False)

    assert str(tmp_path / ".venv") not in {
        entry["path"] for entry in preview["dirs_to_remove"]
    }
    assert not cache_dir.exists()
    assert package_file.exists()
    assert stats["dirs_removed"] == 1


def test_cleanup_removes_virtualenv_only_when_requested(tmp_path):
    venv = tmp_path / ".venv"
    (venv / "lib" / "site-packages").mkdir(parents=True)

    delete_pycache.delete_temporary_items(
        str(tmp_path), verbose=False, remove_venvs=True
    )

    assert not venv.exists()
