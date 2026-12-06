"""Calibrage des knobs globaux (params/global.json) par Nelder-Mead contre le
championnat reel 2025. Minimise MAE points pilotes + MAE constructeurs +
penalite Spearman.

Usage:
    python -m f1sim.tune --runs 150 --maxiter 400 [--seed 7]
Ecrit le meilleur jeu de knobs dans params/global.json (cle "tuned") et
params/tune_history.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from .simulate import SimParams
import f1sim.simulate as S
import f1sim.season as SE
from .season import run_season, validate

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"

# nom, (min, max), valeur par defaut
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


def load_base() -> dict:
    return json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))


def apply_knobs(base: dict, x: np.ndarray) -> dict:
    g = dict(base)
    for (name, lo, hi, _), v in zip(KNOBS, x):
        g[name] = float(np.clip(v, lo, hi))
    return g


def objective(x, base, n_runs, seed, cache):
    key = tuple(np.round(x, 4))
    if key in cache:
        return cache[key]
    g = apply_knobs(base, x)
    params = SimParams.load(PARAMS)
    params.glob = g
    orig_q = S.simulate_qualifying
    SE.simulate_qualifying = lambda xp, rng, c, v, n, noise_q=0.6, **kw: orig_q(
        xp, rng, c, v, n, noise_q=g["noise_scale_quali"], **kw)
    try:
        r = run_season(n_runs=n_runs, seed=seed, params=params, verbose=False)
        v = validate(r)
    finally:
        SE.simulate_qualifying = orig_q
    spear = v["spearman"]
    obj = v["points_mae"] + 0.5 * v["ctor_points_mae"] + 300.0 * max(0.0, 0.90 - spear)
    cache[key] = obj
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=150)
    ap.add_argument("--maxiter", type=int, default=400)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    base = load_base()
    x0 = np.array([base.get(n, d) for n, _, _, d in KNOBS], dtype=float)
    lo = np.array([k[1] for k in KNOBS])
    hi = np.array([k[2] for k in KNOBS])
    cache: dict = {}
    history = []
    t0 = time.time()

    def f(x):
        obj = objective(x, base, args.runs, args.seed, cache)
        history.append({"x": {k[0]: float(np.clip(v, k[1], k[2])) for k, v in zip(KNOBS, x)},
                        "obj": obj})
        print(f"[{len(history):3d}] obj={obj:8.2f} " +
              " ".join(f"{k[0]}={np.clip(v,k[1],k[2]):.3f}" for k, v in zip(KNOBS, x)),
              flush=True)
        return obj

    res = minimize(f, x0, method="Nelder-Mead",
                   options={"maxiter": args.maxiter, "xatol": 0.02, "fatol": 1.0,
                            "initial_simplex": np.clip(
                                np.vstack([x0, x0 + np.eye(len(KNOBS)) * 0.08]), lo, hi)})
    best = apply_knobs(base, np.clip(res.x, lo, hi))
    base.update(best)
    base["tuned"] = {"objective": float(res.fun), "n_runs": args.runs,
                     "seconds": round(time.time() - t0, 1)}
    (PARAMS / "global.json").write_text(json.dumps(base, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    (PARAMS / "tune_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    print("\nMeilleurs knobs:", json.dumps({k[0]: best[k[0]] for k in KNOBS}, indent=2))
    print("obj final:", res.fun, "en", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
