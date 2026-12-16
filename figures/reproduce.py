"""Check that every APGI figure is reproducible from the committed code.

Each series is rebuilt in a temporary mirror of the repository, so the committed
outputs are never overwritten.

* ``v1_2`` (current release): ``figures/v1_2/generate.py`` must reproduce every
  committed output and generated file byte for byte (``MANIFEST.json``,
  ``CAPTIONS.md``, ``index.html``, 32 figures × PNG/PDF/SVG; PNGs by decoded pixels and
  metadata, see ``png_same``). Byte identity holds
  in the environment pinned by ``figures/requirements-figures.lock``; the check
  reports any difference between that lock and the running environment.
* ``v1_0`` (frozen published series): every script must run, regenerate each
  committed output, and produce identical bytes on two independent runs. The
  committed v1.0 images are the published record (macOS build, 2026-07-13) and are
  compared by content only: pixel agreement and canvas size are reported, not
  enforced, because their typography predates the current helper.

Usage::

    python figures/reproduce.py                 # both series
    python figures/reproduce.py --series v1_2   # the CI gate
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as md
import io
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
FIGURES = REPO / "figures"
LOCK = FIGURES / "requirements-figures.lock"
V12_GENERATED = ("MANIFEST.json", "CAPTIONS.md", "index.html")


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment_report() -> list[str]:
    """Differences between the running environment and the figure lock."""
    issues = []
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        if line.startswith("# requires-python "):
            want, have = line.split()[2], platform.python_version()
            if not have.startswith(want + "."):
                issues.append(f"python {have} (lock {want})")
            continue
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name, want = line.split("==", 1)
        try:
            have = md.version(name)
        except md.PackageNotFoundError:
            issues.append(f"{name} missing (lock {want})")
            continue
        if have != want:
            issues.append(f"{name} {have} (lock {want})")
    return issues


def mirror(dest: pathlib.Path) -> pathlib.Path:
    """Copy what the figure scripts read: figures/, protocols/ and the data/ seeds."""
    root = dest / "repo"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "archive")
    shutil.copytree(FIGURES, root / "figures", ignore=ignore)
    shutil.copytree(REPO / "protocols", root / "protocols")
    shutil.copytree(REPO / "data", root / "data", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "cache"))
    return root


def run(cmd: list[str], cwd: pathlib.Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "APGI_DATA_DIR"}  # read the mirror's seeds
    src = str(REPO / "src")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (src, env.get("PYTHONPATH", ""))))
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-8:])
        raise RuntimeError(f"{' '.join(cmd[1:])} failed in {cwd}:\n{tail}")


def png_same(committed: pathlib.Path, rebuilt: pathlib.Path) -> bool:
    """Equal decoded PNGs: mode, size, every pixel and every metadata chunk.

    PNG bytes are not compared. The pinned Pillow compresses through zlib-ng, whose
    output depends on the CPU's vector instructions, so identical images can differ
    in their compressed bytes between machines. PDF and SVG stay byte for byte.
    """
    from PIL import Image

    with Image.open(committed) as a, Image.open(rebuilt) as b:
        return (a.mode, a.size, a.info) == (b.mode, b.size, b.info) and a.tobytes() == b.tobytes()


def png_diff(committed: pathlib.Path, rebuilt: pathlib.Path) -> str:
    """Describe how two PNGs differ: metadata keys, canvas, or pixel share and size."""
    import numpy as np
    from PIL import Image

    with Image.open(committed) as a, Image.open(rebuilt) as b:
        parts = [f"{k}: {a.info.get(k)!r} -> {b.info.get(k)!r}"
                 for k in sorted(set(a.info) | set(b.info)) if a.info.get(k) != b.info.get(k)]
        if (a.mode, a.size) != (b.mode, b.size):
            parts.append(f"{a.mode} {a.size} -> {b.mode} {b.size}")
        else:
            d = np.abs(np.asarray(a, int) - np.asarray(b, int))
            d = d.max(axis=2) if d.ndim == 3 else d
            parts.append(f"{100 * (d > 0).mean():.3f}% pixels differ, max {d.max()}")
    return "; ".join(parts)


def manifest_same(committed: pathlib.Path, rebuilt: pathlib.Path) -> bool:
    """Equal MANIFEST.json apart from PNG digests (compared by png_same instead)."""
    import json

    def masked(path: pathlib.Path) -> dict:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for record in doc.get("figures", []):
            for name in record.get("outputs", {}):
                if name.endswith(".png"):
                    record["outputs"][name] = "png"
        return doc

    return masked(committed) == masked(rebuilt)


def check_v1_2() -> list[str]:
    errors = []
    with tempfile.TemporaryDirectory() as tmp:
        root = mirror(pathlib.Path(tmp))
        built = root / "figures" / "v1_2"
        shutil.rmtree(built / "output")
        for name in V12_GENERATED:
            (built / name).unlink()
        run([sys.executable, "generate.py"], built)
        committed = FIGURES / "v1_2"
        names = sorted(p.name for p in (committed / "output").iterdir() if p.is_file())
        rebuilt = sorted(p.name for p in (built / "output").iterdir() if p.is_file())
        if names != rebuilt:
            errors.append(f"v1_2: output set differs: {sorted(set(names) ^ set(rebuilt))}")
        for name in sorted(set(names) & set(rebuilt)):
            a, b = committed / "output" / name, built / "output" / name
            same = png_same(a, b) if name.endswith(".png") else sha256(a) == sha256(b)
            if not same:
                detail = f" ({png_diff(a, b)})" if name.endswith(".png") else ""
                errors.append(f"v1_2: output/{name} differs from the committed file{detail}")
        for name in V12_GENERATED:
            a, b = committed / name, built / name
            same = manifest_same(a, b) if name == "MANIFEST.json" else sha256(a) == sha256(b)
            if not same:
                errors.append(f"v1_2: {name} differs from the committed file")
    print(f"v1_2: {len(names)} outputs and {len(V12_GENERATED)} generated files compared")
    return errors


def v1_0_scripts(root: pathlib.Path) -> list[pathlib.Path]:
    base = root / "figures" / "v1_0"
    return sorted(base.glob("protocols/p[0-7]_*.py")) + sorted(base.glob("paper[1-4]/generate_*.py"))


def v1_0_outputs(root: pathlib.Path) -> dict[str, pathlib.Path]:
    base = root / "figures" / "v1_0"
    files = list(base.glob("output/*")) + list(base.glob("paper[1-4]/output/*"))
    return {p.relative_to(base).as_posix(): p for p in files if p.suffix in {".png", ".pdf"}}


def build_v1_0(dest: pathlib.Path) -> dict[str, pathlib.Path]:
    root = mirror(dest)
    for path in v1_0_outputs(root).values():
        path.unlink()
    for script in v1_0_scripts(root):
        run([sys.executable, str(script), "--no-show"], script.parent)
    return v1_0_outputs(root)


def compare_png(committed: pathlib.Path, rebuilt: pathlib.Path) -> str:
    import numpy as np
    from PIL import Image

    a = Image.open(io.BytesIO(committed.read_bytes())).convert("RGB")
    b = Image.open(io.BytesIO(rebuilt.read_bytes())).convert("RGB")
    if a.size != b.size:
        return f"canvas {a.size[0]}×{a.size[1]} → {b.size[0]}×{b.size[1]} px"
    diff = np.abs(np.asarray(a, int) - np.asarray(b, int)).max(axis=2)
    return f"{100 * (diff > 0).mean():.2f}% pixels differ"


def check_v1_0() -> list[str]:
    errors = []
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        first, second = build_v1_0(pathlib.Path(t1)), build_v1_0(pathlib.Path(t2))
        committed = v1_0_outputs(REPO)
        missing = sorted(set(committed) - set(first))
        if missing:
            errors.append(f"v1_0: not regenerated by any script: {missing}")
        for name in sorted(set(first) | set(second)):
            if name not in first or name not in second or sha256(first[name]) != sha256(second[name]):
                errors.append(f"v1_0: {name} differs between two runs (nondeterministic)")
        same = 0
        for name in sorted(n for n in committed if n.endswith(".png") and n in first):
            if sha256(committed[name]) == sha256(first[name]):
                same += 1
            else:
                print(f"  v1_0 {name}: content check against the published image: "
                      f"{compare_png(committed[name], first[name])}")
        print(f"v1_0: {len(first)} outputs from {len(v1_0_scripts(REPO))} scripts, deterministic across "
              f"two runs; {same} published PNGs byte-identical")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--series", choices=["v1_2", "v1_0", "all"], default="all")
    args = parser.parse_args()
    env = environment_report()
    if env:
        print("Environment differs from figures/requirements-figures.lock; v1_2 byte identity is "
              "guaranteed only in the locked environment:\n  " + "\n  ".join(env))
    errors = []
    if args.series in ("v1_2", "all"):
        errors += check_v1_2()
    if args.series in ("v1_0", "all"):
        errors += check_v1_0()
    for error in errors:
        print("FAIL", error)
    print("figures reproducible" if not errors else f"{len(errors)} reproducibility failure(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
