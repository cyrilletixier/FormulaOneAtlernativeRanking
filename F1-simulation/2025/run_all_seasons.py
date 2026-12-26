"""Pipeline complet (fetch + prepare + calibrate + sim tour par tour) boucle par saison.

Depuis la racine de F1-simulation/2025:
    python run_all_seasons.py --seasons 2023-2025 --runs 2000
    python run_all_seasons.py --seasons 1982-2026 --runs 2000
    python run_all_seasons.py --seasons 1982-2026 --racedata --runs 2000
    python run_all_seasons.py --seasons 1996-2026 --fetch --runs 2000
    python run_all_seasons.py --seasons 1996-2026 --fetch --runs 2000 --tune --tune-runs 200
    python run_all_seasons.py --seasons 1996-2026 --fetch --runs 2000 --prior 0.7
                                             # shrink du pace pilote vers la saison precedente

Pour chaque saison S:
  - F1SIM_SEASON=S python -m f1sim.fetch_data --season S   (uniquement avec --fetch)
  - F1SIM_SEASON=S python -m f1sim.prepare_data
  - F1SIM_SEASON=S python -m f1sim.calibrate
  - si --tune: les 8 knobs globaux sont remis aux valeurs neutres puis re-tunes
    par Nelder-Mead contre le championnat reel de S (python -m f1sim.tune)
  - F1SIM_SEASON=S python -m f1sim.season --runs R --out results/seasons/S/season_sim.json
  - les params calibres sont snapshotes dans params/seasons/S/

La validation vs championnat reel de chaque saison est agreegee dans
results/all_seasons_sim.json et affichee en tableau.

Notes:
  - les temps au tour 1982-2026 sont inclus dans data/raw/jolpica/laps/ ; --racedata
    les reimporte depuis l'export RaceData, --fetch depuis l'API Jolpica (reseau requis).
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
# une simulation par saison : simulations/<annee>/ (racine du depot)
SIM_ROOT = ROOT.parent.parent / "simulations"
sys.path.insert(0, str(ROOT / "src"))
from f1sim.prepare_data import rounds_of  # noqa: E402

# valeurs neutres des 8 knobs tunables (avant tout tuning), d'apres f1sim/tune.py KNOBS
NEUTRAL_KNOBS = {
    "noise_scale": 0.35, "noise_scale_quali": 0.50, "dnf_scale": 0.50,
    "overtake_base_prob": 0.35, "overtake_pace_gain": 0.55,
    "drs_gain_s": 0.45, "dirty_air_penalty_s": 0.35, "deg_scale": 1.00,
}


def run(cmd, env=None):
    print("\n=== " + " ".join(cmd) + " ===")
    subprocess.run(cmd, cwd=ROOT, check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", default="2025", help="ex: 2023-2025 ou 1996,2000,2010-2026")
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fetch", action="store_true", help="telecharger les temps au tour Jolpica d'abord (reseau requis)")
    ap.add_argument("--racedata", action="store_true",
                    help="importer les temps au tour depuis l'export RaceData (1982-2026) d'abord")
    ap.add_argument("--tune", action="store_true",
                    help="re-tuner les 8 knobs globaux par saison (depuis valeurs neutres) contre le reel de la saison")
    ap.add_argument("--tune-runs", type=int, default=200, help="runs Monte Carlo par evaluation du tuning")
    ap.add_argument("--tune-maxiter", type=int, default=250, help="iterations max du Nelder-Mead par saison")
    ap.add_argument("--prior", type=float, default=0.0,
                    help="poids de la saison courante dans le shrinkage du pace pilote vers la saison "
                         "precedente (0=off, ex 0.7 = 70%% saison courante + 30%% saison precedente). "
                         "Necesite params/seasons/<y-1>/drivers.json (lance les saisons dans l'ordre).")
    args = ap.parse_args()
    seasons = sorted(rounds_of(args.seasons))
    py = sys.executable
    summary = {}
    for y in seasons:
        env = {**os.environ, "F1SIM_SEASON": str(y)}
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        print(f"\n########## SAISON {y} ##########")
        if args.fetch:
            run([py, "-m", "f1sim.fetch_data", "--season", str(y)], env)
        elif args.racedata:
            run([py, "-m", "f1sim.import_racedata", "--seasons", str(y)], env)
        laps_dir = ROOT / "data" / "raw" / "jolpica" / "laps" / str(y)
        if not laps_dir.exists():
            msg = (f"!! pas de temps au tour pour {y} (data/raw/jolpica/laps/{y} absent). "
                   f"Saison sautee: relance avec --racedata (export RaceData) ou --fetch (API Jolpica), "
                   f"ou utilise le backtest results-only: python -m f1sim.multiseason --seasons {y}-{y}")
            print(msg)
            summary[y] = {"skipped": "no lap data"}
            continue
        run([py, "-m", "f1sim.prepare_data"], env)
        run([py, "-m", "f1sim.calibrate"], env)
        if args.prior > 0:
            prev = SIM_ROOT / str(y - 1) / "params" / "drivers.json"
            curp = ROOT / "params" / "drivers.json"
            if prev.exists() and curp.exists():
                cd = json.loads(curp.read_text(encoding="utf-8"))
                pv = json.loads(prev.read_text(encoding="utf-8"))
                w = float(args.prior)
                n = 0
                for d, v in cd.items():
                    if d in pv:
                        for k in ("pace_race_s", "pace_quali_s"):
                            if k in pv[d] and k in v:
                                v[k] = round((1.0 - w) * pv[d][k] + w * v[k], 4)
                                n += 1
                curp.write_text(json.dumps(cd, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"  prior pilotes: {n} coefs shrinkes vers {y-1} (poids courant={w})")
            else:
                print(f"  prior: pas de snapshot {y-1}, pilote non shrink")
        if args.tune:
            gp = ROOT / "params" / "global.json"
            g = json.loads(gp.read_text(encoding="utf-8"))
            g.update(NEUTRAL_KNOBS)
            g.pop("tuned", None)
            gp.write_text(json.dumps(g, indent=2, ensure_ascii=False), encoding="utf-8")
            run([py, "-m", "f1sim.tune", "--runs", str(args.tune_runs),
                 "--maxiter", str(args.tune_maxiter), "--seed", "7"], env)
        out_dir = SIM_ROOT / str(y)
        out_dir.mkdir(parents=True, exist_ok=True)
        run([py, "-m", "f1sim.season", "--runs", str(args.runs), "--seed", str(args.seed),
             "--out", str(out_dir / "season_sim.json")], env)
        pdir = SIM_ROOT / str(y) / "params"
        pdir.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "params").glob("*.json"):
            shutil.copy2(f, pdir / f.name)
        sim = json.loads((out_dir / "season_sim.json").read_text(encoding="utf-8"))
        summary[y] = {"validation": sim["validation"],
                      "n_runs": sim["simulation"]["n_runs"],
                      "seconds": sim["simulation"].get("seconds"),
                      "tuned": bool(args.tune), "prior": args.prior}
    # fusionne avec l'agregat existant : lancer une seule saison ne doit pas effacer les autres
    agg = ROOT / "results" / "all_seasons_sim.json"
    merged = json.loads(agg.read_text(encoding="utf-8")) if agg.exists() else {}
    merged.update({str(k): v for k, v in summary.items()})
    merged = dict(sorted(merged.items(), key=lambda kv: int(kv[0])))
    agg.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nsaison   MAE pts   spearman   top10   MAE ctor   runs   secondes")
    for y in seasons:
        if "skipped" in summary[y]:
            print(f"{y}   SAUTEE ({summary[y]['skipped']})")
            continue
        v = summary[y]["validation"]
        print(f"{y}   {v['points_mae']:8.2f}   {v['spearman']:8.3f}   {v['top10_overlap']:>5}   "
              f"{v['ctor_points_mae']:8.2f}   {summary[y]['n_runs']:5d}   {summary[y]['seconds']:7.1f}")
    print(f"\nAgrege dans {agg} ({len(merged)} saisons au total)")
    print("Attention: params/ a la racine contient les parametres de la DERNIERE saison traitee "
          f"({seasons[-1]}). Pour revenir a la saison 2025 de reference: python run_all.py")


if __name__ == "__main__":
    main()
