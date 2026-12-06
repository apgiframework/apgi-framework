"""Generate fixtures/ssot-v1.2/multiscale-vectors.json from the apgi-lean reference twins (DEV-0010).

    APGI_LEAN_PATH=/path/to/apgi-lean python fixtures/ssot-v1.2/make_multiscale_vectors.py

Every expected value is computed by apgi-lean ``verification/python/apgi_ref.py`` (the Lean-twinned
float64 reference), not by apgi.extensions.multiscale. The trajectory family composes those
primitives in the order of apgi-lean ``ms_event_rate.run`` (mode multi_scale_L1_reset) on stored
inputs, so tests/test_multiscale.py can replay it through apgi.extensions.multiscale.simulate_multiscale.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np

OUT = pathlib.Path(__file__).with_name("multiscale-vectors.json")


def main() -> int:
    lean = pathlib.Path(os.environ["APGI_LEAN_PATH"]).resolve()
    py = lean / "verification" / "python"
    sys.path.insert(0, str(py))
    import apgi_ref as R  # noqa: E402

    commit = subprocess.run(["git", "-C", str(lean), "rev-parse", "HEAD"], capture_output=True, text=True,
                            check=True).stdout.strip()
    src_sha = hashlib.sha256((py / "apgi_ref.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    zs = [-3.0, -1.2, -0.3, 0.0, 0.4, 1.0, 2.5]
    fam: dict[str, list] = {}
    fam["geo_timescale"] = [{"in": [lvl, 0.05, 133.0], "out": R.geo_timescale(lvl, 0.05, 133.0)} for lvl in range(5)]
    fam["gradient_timescale"] = [{"in": [h, 0.01, 30.0], "out": R.gradient_timescale(h, 0.01, 30.0)}
                                 for h in (0.0, 0.25, 0.5, 0.9, 1.0)]
    psi_sets = [(1.0, 1.0, 1.0, 1.0), (1.2, 0.8, 0.5, 2.0), (0.7, 1.5, 3.0, 0.4)]
    fam["psi"] = [{"in": [z, *ps], "out": R.psi(*ps, z)} for ps in psi_sets for z in zs]
    fam["psi_excess"] = [{"in": [z, *ps, 0.42], "out": R.psi_excess(z, *ps, 0.42)} for ps in psi_sets for z in zs]
    fam["psi_small"] = [{"in": [z, g], "out": R.psi_small(z, g)} for z in zs for g in (0.5, 1.0, 3.0)]
    fam["prec_ode_rate"] = [{"in": a, "out": R.prec_ode_rate(*a)} for a in (
        [1.0, 0.5, 2.0, 0.3, 5.0, 0.1, 0.02, 0.01, 2.0],
        [3.0, -1.5, 1.0, -0.8, 1.0, 0.0, 0.5, 0.2, 1.0],
        [0.2, 2.0, 0.2, 2.0, 10.0, 0.3, 0.0, 0.05, 3.0])]
    fam["loop_gain"] = [{"in": a, "out": R.loop_gain(*a)} for a in (
        [0.1, 0.05, 1000.0, 2.0], [0.02, 0.01, 5.0, 2.0], [1e-4, 5e-5, 1000.0, 2.0])]
    fam["ms_drive"] = [{"in": [p, e, g], "out": R.ms_drive(p, e, g)}
                       for p, e, g in ((1.0, 0.3, 1.0), (2.5, -0.4, 0.5), (0.1, 1.7, 0.0))]
    W = [0.1, 0.2, 0.3, 0.2]
    fam["ms_global"] = [{"in": [W, [0.5, -0.2, 1.1, 0.0], 0.2, 0.7],
                         "out": R.ms_global(W, [0.5, -0.2, 1.1, 0.0], 0.2, 0.7)}]
    fam["ms_integrated"] = [{"in": [W, [1.0, 2.0, 0.5, 1.5], [1.0, 0.25, 0.8, 1.0], [0.3, -0.1, 0.05, 0.0], 0.2, 0.4],
                             "out": R.ms_integrated(W, [1.0, 2.0, 0.5, 1.5], [1.0, 0.25, 0.8, 1.0],
                                                    [0.3, -0.1, 0.05, 0.0], 0.2, 0.4)}]
    fam["ms_level_input"] = (
        [{"in": [z, False], "out": R.ms_level_input(z)} for z in zs]
        + [{"in": [z, True, 1.2, 0.8, 0.5, 2.0, 0.42],
            "out": R.ms_level_input(z, True, 1.2, 0.8, 0.5, 2.0, 0.42)} for z in zs])
    taus = [R.geo_timescale(lvl, 0.05, 133.0) for lvl in range(1, 5)]
    lams = [R.leak_gain(0.01, t) for t in taus]
    fam["ms_level_step"] = [{"in": [0.01, taus, [0.3, -0.2, 0.1, 0.0], [1.0, -0.5, 0.2, 2.0]],
                             "out": R.ms_level_step(lams, [0.3, -0.2, 0.1, 0.0], [1.0, -0.5, 0.2, 2.0])}]
    fam["ms_reset_level1"] = [{"in": [[0.8, 0.4, -0.2, 0.1], 0.3], "out": R.ms_reset_level1([0.8, 0.4, -0.2, 0.1], 0.3)}]
    fam["ms_threshold_target"] = [{"in": a, "out": R.ms_threshold_target(*a)} for a in (
        [0.35, 0.5, 5.0, 10.0, math.pi], [0.35, 0.5, 5.0, 10.0, 0.0], [0.62, 2.0, 10.0, 10.0, math.pi],
        [0.62, 2.0, 10.0, 10.0, 0.0], [0.5, 0.0, 3.0, 10.0, 1.0])]
    ph = [0.1, 0.4, -0.3, 2.9, -2.8]
    fam["kuramoto_order"] = [{"in": [ph], "out": list(R.kuramoto_order(ph))},
                             {"in": [[0.7]], "out": list(R.kuramoto_order([0.7]))}]
    fam["kuramoto_rate"] = [{"in": [i, ph, 6.0, 2.0, 0.05, [[0.5, 0.8, 1.0]]],
                             "out": R.kuramoto_rate(i, ph, 6.0, 2.0, 0.05, [(0.5, 0.8, 1.0)])} for i in range(len(ph))]

    # Trajectory: ms_event_rate.run (multi_scale_L1_reset) on stored inputs, apgi_ref primitives only.
    rng = np.random.Generator(np.random.PCG64(20261205))
    n, L, dt, rho, gs, th0, rmax = 600, 4, 0.01, 0.3, 7.5, 0.62, 10.0
    taus6 = [R.geo_timescale(lvl, 0.03, 133.0 ** 0.5) for lvl in range(1, L + 1)]  # short τ so G moves in 6 s
    Z = (2.5 * rng.standard_normal((n, L))).tolist()
    U = rng.random(n).tolist()
    lams6 = [R.leak_gain(dt, t) for t in taus6]
    w, ones = [1.0 / L] * L, [1.0] * L
    G, S_path, B_path = [0.0] * L, [], []
    for t in range(n):
        S = R.ms_integrated(w, ones, ones, G)
        b = R.ignition_prob(gs, S, th0)
        B = int(U[t] < R.hazard_prob(rmax, b, dt))
        S_path.append(S)
        B_path.append(B)
        if B:
            G = R.ms_reset_level1(G, rho)
        G = R.ms_level_step(lams6, G, [R.ms_level_input(float(z)) for z in Z[t]])
    fam["trajectory_L1_reset"] = [{"in": {"dt": dt, "taus": taus6, "rho_retain": rho, "gamma_sig": gs, "theta0": th0,
                                          "r_max": rmax, "z_levels": Z, "u": U},
                                   "out": {"S": S_path, "B": B_path, "G_final": G}}]

    body = {
        "_provenance": {
            "source_repository": "https://github.com/apgiframework/apgi-lean",
            "source_path": "verification/python/apgi_ref.py",
            "source_commit": commit,
            "source_sha256_lf": src_sha,
            "generator": "fixtures/ssot-v1.2/make_multiscale_vectors.py",
            "authority": "APGI SSOT v1.2 §12 (EQ-GEO-1, EQ-GRAD-1, EQ-PSI-1, EQ-MS-1…5, EQ-RESET-2, "
                         "EQ-PREC-ODE-1, EQ-PSI-SMALL-1, EQ-LOOP-1, EQ-KUR-1/2)",
            "tolerance": {"rel": 1e-12, "abs": 1e-12},
            "model_variant": "MV-MULTISCALE-EXT-1",
            "note": "Expected values come from apgi-lean, never from apgi.extensions.multiscale. Regenerate only "
                    "against a pinned apgi-lean commit; record the commit above.",
        },
        "families": fam,
    }
    OUT.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.name}: {sum(len(v) for v in fam.values())} vectors in {len(fam)} families from {commit[:7]}; "
          f"trajectory events {sum(B_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
