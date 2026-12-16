"""Telecharge les temps au tour Jolpica sur la machine de l'utilisateur.

f1db n'a PAS besoin d'etre telecharge ici: prepare_data lit directement le
sous-module du repo voisin ../FormulaOneAtlernativeRanking/data/f1db
(ou F1DB_DATA, ou data/raw/f1db si présent).

Usage (depuis la racine d'une annee, ex F1-simulation/2025):
    python -m f1sim.fetch_data --season 2025            # tous les temps au tour + pilotes
    python -m f1sim.fetch_data --season 2024 --rounds 1 2 3
Les temps au tour existent dans l'API Jolpica depuis 1982. Sans accès à l'API,
import_racedata.py fournit les mêmes données depuis l'export RaceData.
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

JOLPICA_LAPS = "https://api.jolpi.ca/ergast/f1/{season}/{round}/laps.json?limit={limit}&offset={off}"
JOLPICA_DRIVERS = "https://api.jolpi.ca/ergast/f1/{season}/drivers.json?limit=200"
JOLPICA_SCHEDULE = "https://api.jolpi.ca/ergast/f1/{season}.json?limit=100"
PAGE = 100


def season_rounds(season: int) -> list[int]:
    """Nombre de manches d'une saison via le calendrier Jolpica."""
    req = urllib.request.Request(JOLPICA_SCHEDULE.format(season=season),
                                 headers={"User-Agent": "f1-simulation"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    return sorted(int(x["round"]) for x in data["MRData"]["RaceTable"]["Races"])


def _get(url: str, dest: Path, timeout: int = 60) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "f1-simulation-2025"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        f.write(r.read())


def _total(season: int, round_: int, limit: int) -> int:
    req = urllib.request.Request(JOLPICA_LAPS.format(season=season, round=round_, limit=limit, off=0),
                                 headers={"User-Agent": "f1-simulation"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    return int(data["MRData"]["total"])


def fetch_drivers(season: int) -> None:
    dest = RAW / "jolpica" / f"drivers_{season}.json"
    if not dest.exists():
        print(f"telechargement de la liste des pilotes {season}...")
        _get(JOLPICA_DRIVERS.format(season=season), dest, timeout=120)
    print(f"  ok {dest}")


def fetch_laps(season: int, rounds) -> None:
    totals_path = RAW / "jolpica" / f"laps_totals_{season}.json"
    totals = {}
    if totals_path.exists():
        totals = json.loads(totals_path.read_text(encoding="utf-8"))
    for rnd in rounds:
        outdir = RAW / "jolpica" / "laps" / str(season) / f"r{rnd:02d}"
        if str(rnd) not in totals:
            totals[str(rnd)] = _total(season, rnd, PAGE)
            totals_path.parent.mkdir(parents=True, exist_ok=True)
            totals_path.write_text(json.dumps(totals, indent=2), encoding="utf-8")
        total = int(totals[str(rnd)])
        n = 0
        for off in range(0, total, PAGE):
            dest = outdir / f"p{off:05d}.json"
            if dest.exists() and dest.stat().st_size > 200:
                n += 1
                continue
            _get(JOLPICA_LAPS.format(season=season, round=rnd, limit=PAGE, off=off), dest)
            n += 1
        print(f"  round {rnd:02d}: {n} pages ({total} temps)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=int(os.environ.get("F1SIM_SEASON", "2025")))
    ap.add_argument("--rounds", type=int, nargs="*", default=None)
    args = ap.parse_args()
    rounds = args.rounds if args.rounds else season_rounds(args.season)
    fetch_drivers(args.season)
    fetch_laps(args.season, rounds)
    print("\nTermine. Lancer ensuite:  python -m f1sim.prepare_data && python -m f1sim.calibrate")


if __name__ == "__main__":
    main()
