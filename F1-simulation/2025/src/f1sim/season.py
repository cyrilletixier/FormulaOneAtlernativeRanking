"""Rejoue la saison 2025 complete (24 Grands Prix + 6 sprints) en Monte Carlo.

Usage:
    python -m f1sim.season --runs 2000 [--seed 42] [--backend cupy]
Produit results/season_sim.json + comparaison au championnat reel.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .simulate import SimParams, build_vectors, get_xp, simulate_qualifying, simulate_race

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
PARAMS = ROOT / "params"
RESULTS = ROOT / "results"


def load_season() -> dict:
    races = pd.read_csv(PROC / "races.csv")
    entrants = pd.read_csv(PROC / "entrants.csv")
    circuits = pd.read_csv(PROC / "circuits.csv")
    real_drv = pd.read_csv(PROC / "real_driver_standings.csv")
    real_ctor = pd.read_csv(PROC / "real_constructor_standings.csv")
    return {"races": races, "entrants": entrants, "circuits": circuits,
            "real_drv": real_drv, "real_ctor": real_ctor}


def run_season(n_runs: int = 2000, seed: int = 42, backend: str | None = None,
               params: SimParams | None = None, scenario: dict | None = None,
               verbose: bool = True) -> dict:
    import os
    if backend:
        os.environ["F1SIM_BACKEND"] = backend
    xp = get_xp()
    if backend == "cupy":
        rng = xp.random.default_rng(seed)
    else:
        rng = np.random.default_rng(seed)
    params = params or SimParams.load(PARAMS)
    data = load_season()
    races = data["races"].sort_values("round")
    entrants = data["entrants"]
    g = params.glob

    all_drivers = sorted(entrants["driver_id"].unique())
    drv_idx = {d: i for i, d in enumerate(all_drivers)}
    n_drv = len(all_drivers)

    points = np.zeros((n_runs, n_drv))
    ctor_points = {c: np.zeros(n_runs) for c in sorted(entrants["constructor_id"].unique())}
    wins = np.zeros(n_drv)

    t0 = time.time()
    for _, race in races.iterrows():
        rnd = int(race["round"])
        ent = entrants[entrants["round"] == rnd]
        driver_ids = sorted(ent["driver_id"].tolist())
        car_of = dict(zip(ent["driver_id"], ent["constructor_id"]))
        ctor_eng = dict(zip(ent["constructor_id"], ent["engine_id"]))
        if scenario and scenario.get("swap_drivers"):
            for drv, ctor in scenario["swap_drivers"]:
                if drv in car_of:
                    car_of[drv] = ctor
        circuit = params.circuits[race["circuit_id"]]
        vec = build_vectors(params, driver_ids, car_of, ctor_eng, scenario, round_number=rnd)

        # sprint
        if int(race["sprint"]) == 1 and race["sprint_laps"] == race["sprint_laps"]:
            sprint_laps = int(race["sprint_laps"])
            sq_grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                          noise_q=g.get("noise_scale_quali", 0.6),
                                          rain_enabled=bool(g.get("rain_enabled", 1)))
            spos, spts, _ = simulate_race(xp, rng, circuit, sprint_laps, sq_grid, vec, params,
                                          n_runs, g["points_sprint"], is_sprint=True)
            for i, d in enumerate(driver_ids):
                points[:, drv_idx[d]] += np.asarray(spts[:, i])
        # qualifs + course
        grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                   noise_q=g.get("noise_scale_quali", 0.6),
                                   rain_enabled=bool(g.get("rain_enabled", 1)))
        laps = int(race["laps"])
        pos, pts, fl = simulate_race(xp, rng, circuit, laps, grid, vec, params,
                                     n_runs, g["points_race"], is_sprint=False)
        pts_np = np.asarray(pts)
        for i, d in enumerate(driver_ids):
            points[:, drv_idx[d]] += pts_np[:, i]
            ctor_points[car_of[d]] += pts_np[:, i]
        if verbose:
            exp_pts = pts_np.sum(axis=0)
            top = np.argsort(-exp_pts)[:3]
            print(f"  R{rnd:02d} {race['race_dir']:20s} top3 sim: "
                  + ", ".join(f"{driver_ids[i]}({exp_pts[i]:.1f})" for i in top))

    dt = time.time() - t0
    mean_pts = points.mean(axis=0)
    order = np.argsort(-mean_pts)
    sim_standings = [(all_drivers[i], float(mean_pts[i])) for i in order]
    for r in range(n_runs):
        wins[np.argmax(points[r])] += 1
    wins /= n_runs

    return {
        "n_runs": n_runs, "seed": seed, "backend": backend or os.environ.get("F1SIM_BACKEND", "numpy"),
        "seconds": round(dt, 2),
        "driver_points_mean": {all_drivers[i]: float(mean_pts[i]) for i in range(n_drv)},
        "driver_points_std": {all_drivers[i]: float(points[:, i].std()) for i in range(n_drv)},
        "champion_prob": {all_drivers[i]: float(wins[i]) for i in range(n_drv)},
        "constructor_points_mean": {c: float(v.mean()) for c, v in ctor_points.items()},
        "sim_standings": sim_standings,
        "scenario": scenario,
    }


def validate(result: dict, data: dict | None = None) -> dict:
    """Compare la simulation au championnat reel 2025 (points pilotes & constructeurs)."""
    data = data or load_season()
    real = dict(zip(data["real_drv"]["driver_id"], data["real_drv"]["points"]))
    sim = result["driver_points_mean"]
    common = [d for d in real if d in sim]
    mae = float(np.mean([abs(real[d] - sim[d]) for d in common]))
    real_order = sorted(common, key=lambda d: -real[d])
    sim_order = sorted(common, key=lambda d: -sim[d])
    from scipy.stats import spearmanr
    rho = float(spearmanr([real[d] for d in real_order], [sim[d] for d in real_order]).statistic)
    top3_ok = real_order[:3] == sim_order[:3]
    top10_set = set(real_order[:10])
    top10_sim = sum(1 for d in sim_order[:10] if d in top10_set)
    real_ctor = dict(zip(data["real_ctor"]["constructor_id"], data["real_ctor"]["points"]))
    sim_ctor = result["constructor_points_mean"]
    cmae = float(np.mean([abs(real_ctor[c] - sim_ctor[c]) for c in real_ctor if c in sim_ctor]))
    return {"points_mae": round(mae, 2), "spearman": round(rho, 4), "top3_exact": top3_ok,
            "top10_overlap": f"{top10_sim}/10", "ctor_points_mae": round(cmae, 2),
            "real_vs_sim": {d: {"reel": real[d], "sim": round(sim[d], 1)} for d in real_order}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--backend", type=str, default=None, help="numpy ou cupy (GPU)")
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()
    result = run_season(n_runs=args.runs, seed=args.seed, backend=args.backend)
    data = load_season()
    val = validate(result, data)
    out = {"simulation": result, "validation": val}
    RESULTS.mkdir(exist_ok=True)
    out_path = Path(args.out) if args.out else RESULTS / "season_sim.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaison simulee en {result['seconds']}s pour {args.runs} runs "
          f"(backend={result['backend']}).")
    print(f"Validation vs 2025 reel: MAE points={val['points_mae']}, "
          f"Spearman={val['spearman']}, top3 exact={val['top3_exact']}, "
          f"top10={val['top10_overlap']}, MAE constructeurs={val['ctor_points_mae']}")
    print("\nClassement simule (moyenne):")
    for i, (d, p) in enumerate(result["sim_standings"][:10], 1):
        print(f"  {i:2d}. {d:20s} {p:7.1f} pts  P(titre)={result['champion_prob'][d]*100:5.1f}%")
    print(f"\nResultats ecrits dans {out_path}")


if __name__ == "__main__":
    main()
