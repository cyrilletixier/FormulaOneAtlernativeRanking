"""Scenarios what-if sur la saison 2025.

API:
    from f1sim.whatif import run_scenario
    r = run_scenario({"swap_drivers": [["max-verstappen", "mclaren"], ["lando-norris", "red-bull"]]},
                     n_runs=1000)
    r = run_scenario({"driver_delta": {"lando-norris": 0.150}}, n_runs=1000)  # +0.150 s/tour
    r = run_scenario({"car_delta": {"ferrari": 0.100}}, n_runs=1000)          # chassis Ferrari +0.100 s/tour
    r = run_scenario({"engine_delta": {"mercedes": -0.050}}, n_runs=1000)     # moteur Mercedes plus rapide

CLI:
    python -m f1sim.whatif --swap max-verstappen:mclaren lando-norris:red-bull --runs 1000
    python -m f1sim.whatif --driver-delta lando-norris:0.150 --runs 1000
    python -m f1sim.whatif --car-delta ferrari:0.100 --engine-delta mercedes:-0.05 --runs 1000
    python -m f1sim.whatif --baseline --runs 1000   # saison reelle simulee seule (reference)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .season import run_season, validate
from .simulate import SimParams

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"
RESULTS = ROOT / "results"


def make_scenario(swap=None, driver_delta=None, car_delta=None, engine_delta=None) -> dict:
    """Construit le dict scenario. swap: liste de (driver_id, constructor_id)."""
    sc: dict = {}
    if swap:
        sc["swap_drivers"] = [[d, c] for d, c in swap]
    if driver_delta:
        sc["driver_delta"] = driver_delta
    if car_delta:
        sc["car_delta"] = car_delta
    if engine_delta:
        sc["engine_delta"] = engine_delta
    return sc


def run_scenario(scenario: dict | None = None, n_runs: int = 1000, seed: int = 42,
                 verbose: bool = True) -> dict:
    """Lance la saison avec un scenario what-if. Retourne sim + validation vs 2025 reel."""
    scenario = scenario or {}
    params = SimParams.load(PARAMS)
    result = run_season(n_runs=n_runs, seed=seed, params=params, scenario=scenario,
                        verbose=verbose)
    val = validate(result)
    result["validation"] = val
    return result


def summarize(result: dict, baseline: dict | None = None) -> str:
    lines = []
    sim = result["sim_standings"][:10]
    lines.append("Top 10 simule (moyenne Monte Carlo):")
    for i, (d, p) in enumerate(sim, 1):
        extra = ""
        if baseline:
            b = dict(baseline["sim_standings"]).get(d, 0.0)
            extra = f"  (base {b:7.1f}, delta {p - b:+7.1f})"
        lines.append(f"  {i:2d}. {d:20s} {p:7.1f} pts{extra}")
    v = result.get("validation", {})
    if v:
        lines.append(f"Validation vs 2025 reel: MAE={v['points_mae']} Spearman={v['spearman']} "
                     f"top10={v['top10_overlap']} ctorMAE={v['ctor_points_mae']}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--swap", nargs="*", default=[], help="driver:constructor [driver:constructor ...]")
    ap.add_argument("--driver-delta", nargs="*", default=[], help="driver:secondes [+ = plus lent]")
    ap.add_argument("--car-delta", nargs="*", default=[], help="constructor:secondes")
    ap.add_argument("--engine-delta", nargs="*", default=[], help="engine:secondes")
    ap.add_argument("--baseline", action="store_true", help="simule la saison sans scenario (reference)")
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()

    def parse_pairs(items):
        out = []
        for it in items:
            k, v = it.rsplit(":", 1)
            out.append((k, float(v)))
        return out

    scenario = {}
    if args.swap:
        scenario["swap_drivers"] = [[s.split(":")[0], s.split(":")[1]] for s in args.swap]
    dd = parse_pairs(args.driver_delta)
    if dd:
        scenario["driver_delta"] = dict(dd)
    cd = parse_pairs(args.car_delta)
    if cd:
        scenario["car_delta"] = dict(cd)
    ed = parse_pairs(args.engine_delta)
    if ed:
        scenario["engine_delta"] = dict(ed)
    if args.baseline:
        scenario = {}

    res = run_scenario(scenario if scenario else None, n_runs=args.runs, seed=args.seed)
    print(summarize(res))
    RESULTS.mkdir(exist_ok=True)
    out = Path(args.out) if args.out else RESULTS / "whatif.json"
    out.write_text(json.dumps({"scenario": scenario, "simulation": res}, indent=2,
                              ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nEcrit dans {out}")


if __name__ == "__main__":
    main()
