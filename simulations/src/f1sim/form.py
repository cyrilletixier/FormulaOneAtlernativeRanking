"""Experience: la FORME du pilote (coef en fonction des resultats precedents) apporte-t-elle
quelque chose dans la sim tour par tour ?

Idee: apres chaque manche, chaque pilote a une "forme" = EMA de (grid - arrivee) reel
(mode real, info connue en saison) ou simule (mode sim), z-scoree entre pilotes, clippee.
Aux manches suivantes, on applique un delta de rythme:  driver_delta = -gain * sens_d * forme
(negatif = plus rapide; une bonne forme rend plus rapide). sens_d est un coef PAR PILOTE:
soit uniforme (1.0), soit estime sur les resultats reels 2025 (pente de la regression
arrivee_r vs moyenne des 3 arrivees precedentes, par pilote).

Usage:
    python -m f1sim.form --runs 2000 --modes off,real,sim --gains 0,0.05,0.1,0.2,0.4
Ecrit results/form_exp.json et affiche un tableau comparatif (MAE points, rang, position).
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


def estimate_sensitivity(data) -> dict:
    """Coef par pilote: pente de (residu arrivee a la manche r) vs (residu moyen des 3
    manches precedentes), sur les resultats reels. residu = position - grid_position."""
    res = pd.read_csv(PROC / "results.csv")
    grid = pd.read_csv(PROC / "grid.csv")
    gpos = {(r, d): p for r, d, p in zip(grid["round"], grid["driver_id"],
                                         pd.to_numeric(grid["grid_position"], errors="coerce"))}
    res = res.copy()
    res["pos"] = pd.to_numeric(res["position"], errors="coerce")
    res["grid"] = [gpos.get((r, d), np.nan) for r, d in zip(res["round"], res["driver_id"])]
    res["resid"] = res["pos"] - res["grid"]
    sens = {}
    for d, grp in res.groupby("driver_id"):
        grp = grp.sort_values("round")
        r = grp["resid"].to_numpy(dtype=float)
        xs, ys = [], []
        for i in range(len(grp)):
            prev = [r[j] for j in range(max(0, i - 3), i) if not np.isnan(r[j])]
            if prev and not np.isnan(r[i]):
                xs.append(np.mean(prev))
                ys.append(r[i])
        if len(xs) >= 6:
            x = np.array(xs); y = np.array(ys)
            slope = float(np.cov(x, y)[0, 1] / (np.var(x) + 1e-9))
            sens[d] = float(np.clip(slope, -1.0, 2.0))
        else:
            sens[d] = 0.0
    return sens


def run_season_form(n_runs: int, seed: int, params: SimParams, mode: str,
                    gain: float, alpha: float, sens: dict | None,
                    verbose: bool = False) -> dict:
    """Boucle saison avec forme. mode: off | real | sim."""
    xp = get_xp()
    rng = np.random.default_rng(seed)
    data = load_season()
    races = data["races"].sort_values("round")
    entrants = data["entrants"]
    g = params.glob

    all_drivers = sorted(entrants["driver_id"].unique())
    drv_idx = {d: i for i, d in enumerate(all_drivers)}
    n_drv = len(all_drivers)
    points = np.zeros((n_runs, n_drv))
    ctor_points = {c: np.zeros(n_runs) for c in sorted(entrants["constructor_id"].unique())}
    race_pos = {}

    # historique reel (mode real): round -> {driver: grid - arrivee}
    real_perf = {}
    if mode == "real":
        res = pd.read_csv(PROC / "results.csv")
        grid = pd.read_csv(PROC / "grid.csv")
        gpos = {(r, d): p for r, d, p in zip(grid["round"], grid["driver_id"],
                                             pd.to_numeric(grid["grid_position"], errors="coerce"))}
        for _, row in res.iterrows():
            pos = pd.to_numeric(pd.Series([row["position"]]), errors="coerce").iloc[0]
            gp = gpos.get((row["round"], row["driver_id"]), np.nan)
            if pos == pos and gp == gp:
                real_perf.setdefault(int(row["round"]), {})[row["driver_id"]] = float(gp - pos)

    form = {d: 0.0 for d in all_drivers}   # EMA de perf, z-scoree a chaque manche

    def form_deltas(driver_ids, rnd):
        if mode == "off" or gain == 0.0 or rnd <= 1:
            return {}
        vals = np.array([form.get(d, 0.0) for d in driver_ids])
        if vals.std() < 1e-9:
            return {}
        z = np.clip((vals - vals.mean()) / vals.std(), -2.0, 2.0)
        out = {}
        for d, zv in zip(driver_ids, z):
            s = sens.get(d, 1.0) if sens else 1.0
            out[d] = float(-gain * s * zv)
        return out

    def update_form_real(rnd):
        perf = real_perf.get(rnd, {})
        for d, p in perf.items():
            form[d] = (1 - alpha) * form.get(d, 0.0) + alpha * p

    t0 = time.time()
    for _, race in races.iterrows():
        rnd = int(race["round"])
        ent = entrants[entrants["round"] == rnd]
        driver_ids = sorted(ent["driver_id"].tolist())
        car_of = dict(zip(ent["driver_id"], ent["constructor_id"]))
        ctor_eng = dict(zip(ent["constructor_id"], ent["engine_id"]))
        circuit = params.circuits[race["circuit_id"]]
        deltas = form_deltas(driver_ids, rnd)
        scenario = {"driver_delta": deltas} if deltas else None
        vec = build_vectors(params, driver_ids, car_of, ctor_eng, scenario, round_number=rnd)

        if int(race["sprint"]) == 1 and race["sprint_laps"] == race["sprint_laps"]:
            sq_grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                          noise_q=g.get("noise_scale_quali", 0.6),
                                          rain_enabled=bool(g.get("rain_enabled", 1)))
            _, spts, _ = simulate_race(xp, rng, circuit, int(race["sprint_laps"]), sq_grid, vec,
                                       params, n_runs, g["points_sprint"], is_sprint=True)
            for i, d in enumerate(driver_ids):
                points[:, drv_idx[d]] += np.asarray(spts[:, i])

        grid = simulate_qualifying(xp, rng, circuit, vec, n_runs,
                                   noise_q=g.get("noise_scale_quali", 0.6),
                                   rain_enabled=bool(g.get("rain_enabled", 1)))
        pos, pts, _ = simulate_race(xp, rng, circuit, int(race["laps"]), grid, vec, params,
                                    n_runs, g["points_race"], is_sprint=False)
        pts_np = np.asarray(pts)
        race_pos[rnd] = (driver_ids, np.asarray(pos))
        for i, d in enumerate(driver_ids):
            points[:, drv_idx[d]] += pts_np[:, i]
            ctor_points[car_of[d]] += pts_np[:, i]

        if mode == "real":
            update_form_real(rnd)
        elif mode == "sim":
            gpos_sim = np.argsort(np.asarray(grid), axis=1) + 1
            fpos_sim = np.argsort(np.asarray(pos), axis=1) + 1
            perf = (gpos_sim - fpos_sim).mean(axis=0)   # par pilote de la manche
            for i, d in enumerate(driver_ids):
                form[d] = (1 - alpha) * form.get(d, 0.0) + alpha * float(perf[i])
        if verbose:
            print(f"  R{rnd:02d} mode={mode} gain={gain} deltas={len(deltas)}", flush=True)

    mean_pts = points.mean(axis=0)
    order = np.argsort(-mean_pts)
    return {
        "n_runs": n_runs, "mode": mode, "gain": gain, "seconds": round(time.time() - t0, 2),
        "driver_points_mean": {all_drivers[i]: float(mean_pts[i]) for i in range(n_drv)},
        "constructor_points_mean": {c: float(v.mean()) for c, v in ctor_points.items()},
        "sim_standings": [(all_drivers[i], float(mean_pts[i])) for i in order],
        "race_pos": race_pos,
    }


def metrics(full: dict, data: dict) -> dict:
    val = validate({k: full[k] for k in ("driver_points_mean", "constructor_points_mean",
                                          "sim_standings")}, data)
    real = dict(zip(data["real_drv"]["driver_id"], data["real_drv"]["points"]))
    sim = full["driver_points_mean"]
    common = [d for d in real if d in sim]
    real_rank = {d: r + 1 for r, d in enumerate(sorted(common, key=lambda d: -real[d]))}
    sim_rank = {d: r + 1 for r, d in enumerate(sorted(common, key=lambda d: -sim[d]))}
    rank_mae = float(np.mean([abs(real_rank[d] - sim_rank[d]) for d in common]))
    res = pd.read_csv(PROC / "results.csv")
    from .positions import _pos_mae
    maes = []
    for rnd, (driver_ids, pos_arr) in full["race_pos"].items():
        rp = dict(zip(res[res["round"] == rnd]["driver_id"], res[res["round"] == rnd]["position"]))
        m = _pos_mae(pos_arr, driver_ids, rp)
        if m:
            maes.append(m["mae"])
    return {"points_mae": val["points_mae"], "spearman": val["spearman"],
            "top10": val["top10_overlap"], "ctor_mae": val["ctor_points_mae"],
            "rank_mae": round(rank_mae, 3), "race_pos_mae": round(float(np.mean(maes)), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--modes", default="off,real,sim")
    ap.add_argument("--gains", default="0,0.05,0.1,0.2,0.4")
    ap.add_argument("--alpha", type=float, default=0.3)
    ap.add_argument("--sens", default="uniform", choices=["uniform", "data"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    data = load_season()
    params = SimParams.load(PARAMS)
    sens = estimate_sensitivity(data) if args.sens == "data" else None
    if sens:
        print("sens par pilote (pente residus):",
              {k: round(v, 2) for k, v in sorted(sens.items())})

    rows = []
    for mode in args.modes.split(","):
        for gain in [float(x) for x in args.gains.split(",")]:
            if mode == "off" and gain != 0.0:
                continue
            full = run_season_form(args.runs, args.seed, params, mode, gain,
                                   args.alpha, sens, verbose=True)
            m = metrics(full, data)
            rows.append({"mode": mode, "gain": gain, "sens": args.sens, **m})
            print(f"mode={mode:5s} gain={gain:.2f} sens={args.sens} -> {m}", flush=True)

    RESULTS.mkdir(exist_ok=True)
    out = Path(args.out) if args.out else RESULTS / "form_exp.json"
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nEcrit dans {out}")


if __name__ == "__main__":
    main()
