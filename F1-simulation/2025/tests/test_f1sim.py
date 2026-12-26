"""Tests unitaires rapides (sans pytest requis): python tests/test_f1sim.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from f1sim import simulate, season, multiseason  # noqa: E402

PARAMS = ROOT / "params"


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print(f"  ok {msg}")


def ensure_processed_2025():
    """data/processed est réécrit par la dernière saison préparée (run_all_seasons):
    on le reconstruit pour la saison de référence 2025 avant de tester."""
    import os
    import subprocess
    env = {**os.environ, "F1SIM_SEASON": "2025", "PYTHONPATH": str(ROOT / "src")}
    subprocess.run([sys.executable, "-m", "f1sim.prepare_data"], cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL)


def main():
    ensure_processed_2025()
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

    # --- multiseason ---
    check(multiseason.points_table(2025) == [25, 18, 15, 12, 10, 8, 6, 4, 2, 1],
          "barème 2025 = 25-18-...-1")
    check(multiseason.points_table(2005) == [10, 8, 6, 5, 4, 3, 2, 1], "barème 2005 = 10-8-...-1")
    check(multiseason.points_table(1975) == [9, 6, 4, 3, 2, 1], "barème 1975 = 9-6-...-1")
    check(multiseason.points_table(2024, sprint=True) == [8, 7, 6, 5, 4, 3, 2, 1],
          "barème sprint 2024 = 8..1")
    check(multiseason.age_adjust(28) == 0.0 and multiseason.age_adjust(35) < 0
          and multiseason.age_adjust(20) < 0, "courbe d'âge: pic ~28-30, déclin des deux côtés")
    check(abs(multiseason.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-9,
          "spearman anti-corrélé = -1")
    # 2022 est dans la table REGULATION_YEARS (-> "reglement"); on teste la détection
    # data-driven sur une année hors table (2021).
    resets = multiseason.detect_regulation_resets({
        2020: {"a": 8.0, "b": 5.0, "c": 2.0, "d": 1.0},
        2021: {"a": 1.0, "b": 2.0, "c": 8.0, "d": 5.0},
    })
    check(resets[2021] == "detecte", "reset 2021 détecté par chute de corrélation")
    check(multiseason.detect_regulation_resets({2021: {"a": 1.0}, 2022: {"a": 2.0}})[2022] == "reglement",
          "2022 reconnu comme reset réglementaire (table)")
    sim = multiseason.MultiseasonSim(morale_gain=0.15, seed=1)
    sim.morale["x"] = 0.0
    for _ in range(10):
        sim.morale["x"] = (1 - sim.morale_alpha) * sim.morale["x"] + sim.morale_alpha * 5.0
    check(0 < sim.morale["x"] <= 6.0, "EMA du moral bornée et positive après surperfs")

    print("\nTous les tests passent.")


if __name__ == "__main__":
    main()
