"""Tests unitaires rapides (sans pytest requis): python tests/test_f1sim.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from f1sim import simulate, season  # noqa: E402

PARAMS = ROOT / "params"


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print(f"  ok {msg}")


def main():
    for f in ["drivers.json", "cars.json", "engines.json", "circuits.json", "global.json"]:
        check((PARAMS / f).exists(), f"params/{f} present")
    drivers = json.loads((PARAMS / "drivers.json").read_text(encoding="utf-8"))
    cars = json.loads((PARAMS / "cars.json").read_text(encoding="utf-8"))
    circuits = json.loads((PARAMS / "circuits.json").read_text(encoding="utf-8"))
    glob = json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))
    check(len(drivers) >= 20, "au moins 20 pilotes calibres")
    check(len(cars) >= 10, "au moins 10 voitures calees")
    check(len(circuits) >= 24, "au moins 24 circuits calibres")
    fastest = min(drivers, key=lambda d: drivers[d]["pace_race_s"])
    slowest = max(drivers, key=lambda d: drivers[d]["pace_race_s"])
    check(drivers[fastest]["pace_race_s"] < 0 < drivers[slowest]["pace_race_s"],
          f"paces pilotes encadrees ({fastest} < 0 < {slowest})")

    res = season.run_season(n_runs=8, seed=1, verbose=False)
    check("driver_points_mean" in res and len(res["driver_points_mean"]) == len(drivers),
          "run_season produit des points pour chaque pilote")
    check(all(v >= 0 for v in res["driver_points_mean"].values()), "points toujours >= 0")

    ctors = sorted(cars)
    d0, d1 = sorted(drivers)[0], sorted(drivers)[1]
    sc = {"swap_drivers": [[d0, ctors[0]], [d1, ctors[1]]],
          "driver_delta": {d0: 0.15}, "car_delta": {ctors[0]: 0.1}}
    res2 = season.run_season(n_runs=8, seed=1, scenario=sc, verbose=False)
    check("driver_points_mean" in res2, "scenario what-if fonctionne")

    print("\nTous les tests passent.")


if __name__ == "__main__":
    main()
