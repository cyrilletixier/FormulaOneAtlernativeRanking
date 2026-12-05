"""Telecharge les temps au tour Jolpica sur la machine de l'utilisateur.

f1db n'a PAS besoin d'etre telecharge ici: prepare_data lit directement le
sous-module du repo voisin ../FormulaOneAtlernativeRanking/data/f1db
(ou F1DB_DATA, ou data/raw/f1db si présent).

Usage (depuis la racine de f1-simulation-2025):
    python -m f1sim.fetch_data            # tous les temps au tour 2025 + liste pilotes
    python -m f1sim.fetch_data --rounds 1 2 3
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

JOLPICA_LAPS = "https://api.jolpi.ca/ergast/f1/2025/{round}/laps.json?limit={limit}&offset={off}"
JOLPICA_DRIVERS = "https://api.jolpi.ca/ergast/f1/drivers.json?limit=200"
ROUNDS = list(range(1, 25))
PAGE = 100


def _get(url: str, dest: Path, timeout: int = 60) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "f1-simulation-2025"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        f.write(r.read())


def _total(round_: int, limit: int) -> int:
    req = urllib.request.Request(JOLPICA_LAPS.format(round=round_, limit=limit, off=0),
                                 headers={"User-Agent": "f1-simulation-2025"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    return int(data["MRData"]["total"])


def fetch_drivers() -> None:
    dest = RAW / "jolpica" / "drivers.json"
    if not dest.exists():
        print("telechargement de la liste des pilotes...")
        _get(JOLPICA_DRIVERS, dest, timeout=120)
    print(f"  ok {dest}")


def fetch_laps(rounds) -> None:
    totals_path = RAW / "jolpica" / "laps_totals_2025.json"
    totals = {}
    if totals_path.exists():
        totals = json.loads(totals_path.read_text(encoding="utf-8"))
    for rnd in rounds:
        outdir = RAW / "jolpica" / "laps" / "2025" / f"r{rnd:02d}"
        if str(rnd) not in totals:
            totals[str(rnd)] = _total(rnd, PAGE)
            totals_path.parent.mkdir(parents=True, exist_ok=True)
            totals_path.write_text(json.dumps(totals, indent=2), encoding="utf-8")
        total = int(totals[str(rnd)])
        n = 0
        for off in range(0, total, PAGE):
            dest = outdir / f"p{off:05d}.json"
            if dest.exists() and dest.stat().st_size > 200:
                n += 1
                continue
            _get(JOLPICA_LAPS.format(round=rnd, limit=PAGE, off=off), dest)
            n += 1
        print(f"  round {rnd:02d}: {n} pages ({total} temps)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, nargs="*", default=None)
    args = ap.parse_args()
    rounds = args.rounds if args.rounds else ROUNDS
    fetch_drivers()
    fetch_laps(rounds)
    print("\nTermine. Lancer ensuite:  python -m f1sim.prepare_data && python -m f1sim.calibrate")


if __name__ == "__main__":
    main()
