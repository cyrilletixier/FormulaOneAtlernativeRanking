"""Pipeline complet: preparation des donnees, calibration, saison simulee, docs, tests.

Depuis la racine de f1-simulation-2025:
    python run_all.py                 # runs=2000 par defaut
    python run_all.py --runs 20000    # plus de precision Monte Carlo
    python run_all.py --fetch         # telecharge d'abord les temps au tour (reseau requis)

f1db est lu directement depuis le sous-module du repo voisin
../FormulaOneAtlernativeRanking/data/f1db (rien a telecharger).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(cmd):
    print("\n=== " + " ".join(cmd) + " ===")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    subprocess.run(cmd, cwd=ROOT, check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fetch", action="store_true", help="telecharger les temps au tour d'abord")
    args = ap.parse_args()
    py = sys.executable
    if args.fetch:
        run([py, "-m", "f1sim.fetch_data"])
    run([py, "-m", "f1sim.prepare_data"])
    run([py, "-m", "f1sim.calibrate"])
    run([py, "-m", "f1sim.season", "--runs", str(args.runs), "--seed", str(args.seed)])
    run([py, "-m", "f1sim.report"])
    run([py, "tests/test_f1sim.py"])
    print("\nTermine. Voir docs/PARAMETRES.md, docs/CALIBRATION.md et results/season_sim.json")


if __name__ == "__main__":
    main()
