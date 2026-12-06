"""Tuning des knobs globaux en minimisant l'ECART DE POSITION (course + championnat)
plutot que l'ecart de points.

Usage:
    python -m f1sim.tune_positions --runs 150 --maxiter 220 --seed 7
Ecrit les meilleurs knobs dans params/positions_tuned.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from .simulate import SimParams
from .positions import run_season_full, position_metrics
from .season import load_season

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"

KNOBS = [
    ("noise_scale", 0.15, 0.80, 0.35),
    ("noise_scale_quali", 0.20, 0.90, 0.50),
    ("dnf_scale", 0.20, 1.00, 0.50),
    ("overtake_base_prob", 0.10, 0.60, 0.35),
    ("overtake_pace_gain", 0.20, 1.20, 0.55),
    ("drs_gain_s", 0.20, 0.80, 0.45),
    ("dirty_air_penalty_s", 0.10, 0.70, 0.35),
    ("deg_scale", 0.50, 2.00, 1.00),
]


def apply_knobs(base: dict, x: np.ndarray) -> dict:
    g = dict(base)
    for (name, lo, hi, _), v in zip(KNOBS, x):
        g[name] = float(np.clip(v, lo, hi))
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=150)
    ap.add_argument("--maxiter", type=int, default=220)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--freeze", type=str, default="",
                    help="knobs geles, separes par des virgules")
    ap.add_argument("--out", type=str, default="positions_tuned.json")
    args = ap.parse_args()

    global KNOBS
    if args.freeze:
        frozen = set(args.freeze.split(","))
        KNOBS = [k for k in KNOBS if k[0] not in frozen]

    base = json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))
    data = load_season()
    x0 = np.array([base.get(n, d) for n, _, _, d in KNOBS], dtype=float)
    lo = np.array([k[1] for k in KNOBS])
    hi = np.array([k[2] for k in KNOBS])
    cache: dict = {}
    t0 = time.time()
    n_eval = 0

    def objective(x):
        nonlocal n_eval
        key = tuple(np.round(x, 4))
        if key in cache:
            return cache[key]
        n_eval += 1
        g = apply_knobs(base, x)
        params = SimParams.load(PARAMS)
        params.glob = g
        full = run_season_full(n_runs=args.runs, seed=args.seed, params=params, verbose=False)
        m = position_metrics(full, data)
        obj = (m["race_pos_mae"] + 0.5 * (m["sprint_pos_mae"] or 0)
               + 2.0 * m["champ_rank_mae"])
        cache[key] = obj
        if n_eval % 10 == 0 or n_eval < 5:
            print(f"[{n_eval:3d}] obj={obj:6.3f} race_mae={m['race_pos_mae']:.3f} "
                  f"rank_mae={m['champ_rank_mae']:.3f} "
                  + " ".join(f"{k[0]}={np.clip(v, k[1], k[2]):.3f}" for k, v in zip(KNOBS, x)),
                  flush=True)
        return obj

    res = minimize(objective, x0, method="Nelder-Mead",
                   options={"maxiter": args.maxiter, "xatol": 0.02, "fatol": 0.05,
                            "initial_simplex": np.clip(
                                np.vstack([x0, x0 + np.eye(len(KNOBS)) * 0.08]), lo, hi)})
    best = apply_knobs(base, np.clip(res.x, lo, hi))
    out = {"knobs": {k[0]: best[k[0]] for k in KNOBS},
           "objective": float(res.fun), "n_runs": args.runs,
           "n_eval": n_eval, "seconds": round(time.time() - t0, 1)}
    (PARAMS / args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    print("\nMeilleurs knobs (objectif position):", json.dumps(out["knobs"], indent=2))
    print("obj final:", res.fun, f"({n_eval} evals en {out['seconds']}s)")


if __name__ == "__main__":
    main()
