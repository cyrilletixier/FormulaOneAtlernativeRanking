"""Analyse de la simulation par ECART DE POSITION (course, qualifs, championnat)
plutot que par ecart de points.

Usage:
    python -m f1sim.positions --runs 2000 --seed 42 [--out results/position_analysis.json]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .simulate import SimParams, build_vectors, get_xp, simulate_qualifying, simulate_race
from .season import load_season, validate

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"
PROC = ROOT / "data" / "processed"
RESULTS = ROOT / "results"


def run_season_full(n_runs: int = 2000, seed: int = 42, params: SimParams | None = None,
                    verbose: bool = False) -> dict:
    """Comme run_season, mais garde les positions finales de chaque course/sprint/qualif."""
    import os
    xp = get_xp()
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
    race_pos = {}    # round -> (driver_ids, positions (n_runs, n))
    sprint_pos = {}
    quali_pos = {}

    t0 = time.time()
    for _, race in races.iterrows():
        rnd = int(race["round"])
        ent = entrants[entrants["round"] == rnd]
        driver_ids = sorted(ent["driver_id"].tolist())
        car_of = dict(zip(ent["driver_id"], ent["constructor_id"]))
        ctor_eng = dict(zip(ent["constructor_id"], ent["engine_id"]))
        circuit = params.circuits[race["circuit_id"]]
        vec = build_vectors(params, driver_ids, car_of, ctor_eng, round_number=rnd)

        if int(race["sprint"]) == 1 and race["sprint_laps"] == race["sprint_laps"]:
            sprint_laps = int(race["sprint_laps"])
            sq_grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                          noise_q=g.get("noise_scale_quali", 0.6),
                                          rain_enabled=bool(g.get("rain_enabled", 1)))
            spos, spts, _ = simulate_race(xp, rng, circuit, sprint_laps, sq_grid, vec, params,
                                          n_runs, g["points_sprint"], is_sprint=True)
            sprint_pos[rnd] = (driver_ids, np.asarray(spos))
            for i, d in enumerate(driver_ids):
                points[:, drv_idx[d]] += np.asarray(spts[:, i])

        grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                   noise_q=g.get("noise_scale_quali", 0.6),
                                   rain_enabled=bool(g.get("rain_enabled", 1)))
        quali_pos[rnd] = (driver_ids, np.asarray(grid))
        laps = int(race["laps"])
        pos, pts, fl = simulate_race(xp, rng, circuit, laps, grid, vec, params,
                                     n_runs, g["points_race"], is_sprint=False)
        pts_np = np.asarray(pts)
        race_pos[rnd] = (driver_ids, np.asarray(pos))
        for i, d in enumerate(driver_ids):
            points[:, drv_idx[d]] += pts_np[:, i]
            ctor_points[car_of[d]] += pts_np[:, i]
        if verbose:
            print(f"  R{rnd:02d} ok", flush=True)

    dt = time.time() - t0
    mean_pts = points.mean(axis=0)
    order = np.argsort(-mean_pts)
    wins = np.zeros(n_drv)
    for r in range(n_runs):
        wins[np.argmax(points[r])] += 1
    wins /= n_runs
    return {
        "n_runs": n_runs, "seed": seed, "seconds": round(dt, 2),
        "driver_points_mean": {all_drivers[i]: float(mean_pts[i]) for i in range(n_drv)},
        "driver_points_std": {all_drivers[i]: float(points[:, i].std()) for i in range(n_drv)},
        "champion_prob": {all_drivers[i]: float(wins[i]) for i in range(n_drv)},
        "constructor_points_mean": {c: float(v.mean()) for c, v in ctor_points.items()},
        "sim_standings": [(all_drivers[i], float(mean_pts[i])) for i in order],
        "race_pos": race_pos, "sprint_pos": sprint_pos, "quali_pos": quali_pos,
        "all_drivers": all_drivers,
    }


def _pos_mae(pos_arr, driver_ids, real_pos: dict) -> dict:
    """pos_arr: (n_runs, n) positions[:, p] = index pilote en rang p+1.
    Retourne MAE de position vs reel, top3 exact, top10 hit (moyennes sur les runs)."""
    n_runs, n = pos_arr.shape
    sim_pos = np.argsort(pos_arr, axis=1) + 1          # (n_runs, n) rang par pilote
    real_pos = {d: pd.to_numeric(pd.Series([p]), errors="coerce").iloc[0] for d, p in real_pos.items()}
    idx = [i for i, d in enumerate(driver_ids) if d in real_pos and real_pos[d] == real_pos[d]]
    if not idx:
        return None
    rp = np.array([real_pos[driver_ids[i]] for i in idx], dtype=float)
    sp = sim_pos[:, idx]                                # (n_runs, k)
    mae_runs = np.abs(sp - rp[None, :]).mean(axis=1)    # MAE par run
    mae = float(mae_runs.mean())
    # top3 / top10 par run (ordre = rang sim)
    sim_order = np.argsort(sp, axis=1)                  # indices croissants = rang croissant
    real_order = np.argsort(rp)
    top3 = float(np.mean([np.array_equal(sim_order[r, :3], real_order[:3]) for r in range(n_runs)]))
    real_top10 = set(real_order[:10].tolist())
    top10 = float(np.mean([len(set(sim_order[r, :10].tolist()) & real_top10) / 10 for r in range(n_runs)]))
    return {"mae": mae, "top3_exact": top3, "top10": top10, "n": len(idx)}


def position_metrics(full: dict, data: dict | None = None) -> dict:
    data = data or load_season()
    res = pd.read_csv(PROC / "results.csv")
    sres = pd.read_csv(PROC / "sprint_results.csv")
    qual = pd.read_csv(PROC / "qualifying.csv")

    race_maes, race_top3, race_top10, per_race = [], [], [], {}
    for rnd, (driver_ids, pos_arr) in full["race_pos"].items():
        real_pos = dict(zip(res[res["round"] == rnd]["driver_id"], res[res["round"] == rnd]["position"]))
        m = _pos_mae(pos_arr, driver_ids, real_pos)
        if m:
            race_maes.append(m["mae"]); race_top3.append(m["top3_exact"]); race_top10.append(m["top10"])
            per_race[rnd] = m
    sprint_maes = []
    for rnd, (driver_ids, pos_arr) in full["sprint_pos"].items():
        real_pos = dict(zip(sres[sres["round"] == rnd]["driver_id"], sres[sres["round"] == rnd]["position"]))
        m = _pos_mae(pos_arr, driver_ids, real_pos)
        if m:
            sprint_maes.append(m["mae"])
    quali_maes = []
    for rnd, (driver_ids, grid) in full["quali_pos"].items():
        real_pos = dict(zip(qual[qual["round"] == rnd]["driver_id"], qual[qual["round"] == rnd]["position"]))
        m = _pos_mae(grid, driver_ids, real_pos)
        if m:
            quali_maes.append(m["mae"])

    # classement championnat: rang reel vs rang sim (points moyens)
    real = dict(zip(data["real_drv"]["driver_id"], data["real_drv"]["points"]))
    sim = full["driver_points_mean"]
    common = [d for d in real if d in sim]
    real_rank = {d: r + 1 for r, d in enumerate(sorted(common, key=lambda d: -real[d]))}
    sim_rank = {d: r + 1 for r, d in enumerate(sorted(common, key=lambda d: -sim[d]))}
    rank_mae = float(np.mean([abs(real_rank[d] - sim_rank[d]) for d in common]))
    from scipy.stats import spearmanr
    rho_rank = float(spearmanr([real_rank[d] for d in common], [sim_rank[d] for d in common]).statistic)

    out = {
        "race_pos_mae": round(float(np.mean(race_maes)), 3) if race_maes else None,
        "race_top3_exact": round(float(np.mean(race_top3)), 3) if race_top3 else None,
        "race_top10": round(float(np.mean(race_top10)), 3) if race_top10 else None,
        "sprint_pos_mae": round(float(np.mean(sprint_maes)), 3) if sprint_maes else None,
        "quali_pos_mae": round(float(np.mean(quali_maes)), 3) if quali_maes else None,
        "champ_rank_mae": round(rank_mae, 3),
        "champ_rank_spearman": round(rho_rank, 4),
        "per_race": {str(k): {kk: (round(vv, 3) if isinstance(vv, float) else vv)
                              for kk, vv in v.items()} for k, v in sorted(per_race.items())},
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()
    full = run_season_full(n_runs=args.runs, seed=args.seed, verbose=True)
    data = load_season()
    val = validate({k: v for k, v in full.items() if k in
                    ("driver_points_mean", "constructor_points_mean", "sim_standings")}, data)
    posm = position_metrics(full, data)
    out = {"runs": args.runs, "seed": args.seed, "seconds": full["seconds"],
           "points_validation": val, "position_validation": posm}
    RESULTS.mkdir(exist_ok=True)
    out_path = Path(args.out) if args.out else RESULTS / "position_analysis.json"
    # per_race only, pas les gros tableaux
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "position_validation"}, indent=2)[:600])
    print(json.dumps({k: v for k, v in posm.items() if k != "per_race"}, indent=2))
    print(f"\nEcrit dans {out_path}")


if __name__ == "__main__":
    main()
