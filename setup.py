"""Build hook: ship the specification bundle inside the wheel.

``apgi.protocols`` and ``apgi.spec_bundle`` read the protocol lock and the
specification bundle (protocols/, specifications/, fixtures/, traceability/,
gates/, releases/ and bundle/SHA256SUMS). In a source checkout they read the
repository directories; an installed wheel has no repository, so this hook copies
the same directories into ``apgi/_bundle`` at build time. The repository stays
the single source: nothing is duplicated in ``src/``.
"""

import pathlib
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = pathlib.Path(__file__).resolve().parent
BUNDLE_DIRS = ("protocols", "specifications", "fixtures", "traceability", "gates", "releases")


class BuildPyWithBundle(build_py):
    def run(self):
        super().run()
        target = pathlib.Path(self.build_lib) / "apgi" / "_bundle"
        if target.exists():
            shutil.rmtree(target)
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
        for name in BUNDLE_DIRS:
            if (ROOT / name).is_dir():
                shutil.copytree(ROOT / name, target / name, ignore=ignore)
        (target / "bundle").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "bundle" / "SHA256SUMS", target / "bundle" / "SHA256SUMS")


setup(cmdclass={"build_py": BuildPyWithBundle})
