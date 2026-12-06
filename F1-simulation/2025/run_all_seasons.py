"""Pipeline complet (fetch + prepare + calibrate + sim tour par tour) boucle par saison.

Depuis la racine de F1-simulation/2025:
    python run_all_seasons.py --seasons 2023-2025 --runs 2000
    python run_all_seasons.py --seasons 1996-2026 --fetch --runs 2000

Pour chaque saison S:
  - F1SIM_SEASON=S python -m f1sim.fetch_data --season S   (uniquement avec --fetch)
  - F1SIM_SEASON=S python -m f1sim.prepare_data
  - F1SIM_SEASON=S python -m f1sim.calibrate
  - F1SIM_SEASON=S python -m f1sim.season --runs R --out results/seasons/S/season_sim.json
  - les params calibres sont snapshotes dans params/seasons/S/

La validation vs championnat reel de chaque saison est agreegee dans
results/all_seasons_sim.json et affichee en tableau.

Notes:
  - les temps au tour Jolpica n'existent que depuis 1996 (--fetch necessite le reseau,
    a lancer sur la machine de l'utilisateur).
  - f1db (resultats, qualifs, grilles, stands) est lu en local depuis le sous-module
    voisin, toutes saisons 1950-2026.
  - data/processed/ et params/ sont reecrits a chaque saison (c'est le snapshot
    params/seasons/S/ + results/seasons/S/ qui fait foi).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from f1sim.prepare_data import rounds_of  # noqa: E402


def run(cmd, env=None):
    print("\n=== " + " ".join(cmd) + " ===")
    subprocess.run(cmd, cwd=ROOT, check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", default="2025", help="ex: 2023-2025 ou 1996,2000,2010-2026")
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fetch", action="store_true", help="telecharger les temps au tour Jolpica d'abord (reseau requis)")
    args = ap.parse_args()
    seasons = sorted(rounds_of(args.seasons))
    py = sys.executable
    summary = {}
    for y in seasons:
        env = {**os.environ, "F1SIM_SEASON": str(y)}
        print(f"\n########## SAISON {y} ##########")
        if args.fetch:
            run([py, "-m", "f1sim.fetch_data", "--season", str(y)], env)
        run([py, "-m", "f1sim.prepare_data"], env)
        run([py, "-m", "f1sim.calibrate"], env)
        out_dir = ROOT / "results" / "seasons" / str(y)
        out_dir.mkdir(parents=True, exist_ok=True)
        run([py, "-m", "f1sim.season", "--runs", str(args.runs), "--seed", str(args.seed),
             "--out", str(out_dir / "season_sim.json")], env)
        pdir = ROOT / "params" / "seasons" / str(y)
        pdir.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "params").glob("*.json"):
            shutil.copy2(f, pdir / f.name)
        sim = json.loads((out_dir / "season_sim.json").read_text(encoding="utf-8"))
        summary[y] = {"validation": sim["validation"],
                      "n_runs": sim["simulation"]["n_runs"],
                      "seconds": sim["simulation"].get("seconds")}
    agg = ROOT / "results" / "all_seasons_sim.json"
    agg.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nsaison   MAE pts   spearman   top10   MAE ctor   runs   secondes")
    for y in seasons:
        v = summary[y]["validation"]
        print(f"{y}   {v['points_mae']:8.2f}   {v['spearman']:8.3f}   {v['top10_overlap']:>5}   "
              f"{v['ctor_points_mae']:8.2f}   {summary[y]['n_runs']:5d}   {summary[y]['seconds']:7.1f}")
    print(f"\nAgrege dans {agg}")


if __name__ == "__main__":
    main()
