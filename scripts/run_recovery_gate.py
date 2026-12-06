"""Run the SSOT v1.2 §17 recovery study (TC-08d–g) and write its evidence (DEV-0011).

    python scripts/run_recovery_gate.py            # write evidence/runs/AUD-EXEC-01-recovery-gate.json
    python scripts/run_recovery_gate.py --check    # exit 1 if the committed report is stale
    python scripts/run_recovery_gate.py --jobs 4   # blocks in parallel processes

The design is specifications/recovery/recovery-design.json (copied from apgi-lean); every
quantity that fails the gate must have exactly one disposition in
specifications/recovery/recovery-dispositions.yaml. The script exits 1 if that check fails.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from apgi import recovery_gate as RG  # noqa: E402

OUT = ROOT / "evidence" / "runs" / "AUD-EXEC-01-recovery-gate.json"


def _rounded(x, nd: int = 9):
    if isinstance(x, float):
        return round(x, nd)
    if isinstance(x, dict):
        return {k: _rounded(v, nd) for k, v in x.items()}
    if isinstance(x, list):
        return [_rounded(v, nd) for v in x]
    return x


def _block(name: str) -> tuple[str, dict]:
    return name, RG.run_block(RG.load_design(), name)


def build(jobs: int) -> dict:
    design = RG.load_design()
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as pool:
        blocks = dict(pool.map(_block, list(design["blocks"])))
    rep = RG.run_study(design, blocks)
    rep["dispositions_check"] = RG.check_dispositions(rep)
    rep["note"] = ("Targets and gate are SSOT §17 readings (r > 0.85 registered target; median range-scaled error "
                   "< 0.20 proposed, pending amendment). Oracle every-step event observation bounds what behaviour "
                   "identifies (CL-46). Recovery failure is never falsification; failing quantities carry the "
                   "author's dispositions and are not freely fitted.")
    return json.loads(json.dumps(_rounded(rep), allow_nan=True))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    args = ap.parse_args(argv)
    rep = build(args.jobs)
    if args.check:
        old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
        if old != rep:
            print(f"{OUT.relative_to(ROOT)} is stale: rerun scripts/run_recovery_gate.py", file=sys.stderr)
            return 1
        print(f"{OUT.relative_to(ROOT)} is current")
    else:
        OUT.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {OUT.relative_to(ROOT)}")
    for key, ok in rep["verdicts"].items():
        print(f"  {key:24s} {'pass' if ok else 'FAIL (disposition required)'}")
    if rep["dispositions_check"]:
        print("disposition problems:\n  " + "\n  ".join(rep["dispositions_check"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
