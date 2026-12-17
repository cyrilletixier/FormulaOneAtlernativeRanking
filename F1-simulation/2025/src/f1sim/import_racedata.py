"""Importe les temps au tour 1982-2026 depuis l'export TracingInsights RaceData.

L'export (data.zip, ~10 Mo, publié sur GitHub) reprend la base Jolpica/Ergast :
temps au tour de toutes les courses depuis 1982. Ce script le convertit au même
format que fetch_data.py (pages JSON Jolpica), pour que prepare_data.py et la
suite fonctionnent sans changement, et sans accès à l'API Jolpica.

Correction appliquée : si, dans une course, des tours sont attribués à un pilote
absent du résultat et qu'un seul pilote classé n'a aucun tour, les tours lui sont
réattribués (cas de Rafael Câmara, saisi comme Pietro Fittipaldi au Brésil, au
Qatar et à Abu Dhabi 2026).

Usage (depuis F1-simulation/2025) :
    python -m f1sim.import_racedata --seasons 1982-2026
    python -m f1sim.import_racedata --seasons 2010-2012 --zip chemin/vers/data.zip
    python -m f1sim.import_racedata --seasons 1982-2026 --force   # réécrit l'existant

Sans --zip, l'archive est téléchargée une fois dans data/raw/racedata/data.zip.
Une manche déjà présente (ex. 2025, téléchargée depuis Jolpica) n'est pas
réécrite, sauf avec --force.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

from .prepare_data import rounds_of

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
RACEDATA_URL = "https://github.com/TracingInsights/RaceData/releases/latest/download/data.zip"
FIRST_SEASON = 1982


def _ms_to_text(ms: int) -> str:
    minutes, rest = divmod(ms, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{minutes}:{seconds:02d}.{millis:03d}" if minutes else f"{seconds}.{millis:03d}"


def _read(zf: zipfile.ZipFile, name: str) -> list[dict[str, str]]:
    path = next(n for n in zf.namelist() if n.endswith("/" + name) or n == name)
    with zf.open(path) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))


def _zip_path(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    dest = RAW / "racedata" / "data.zip"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"téléchargement de {RACEDATA_URL} ...")
        req = urllib.request.Request(RACEDATA_URL, headers={"User-Agent": "f1-simulation"})
        with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
            f.write(r.read())
    return dest


def _mr(url: str, total: int, table: dict) -> dict:
    return {"MRData": {"xmlns": "", "series": "f1", "url": url, "limit": str(total),
                       "offset": "0", "total": str(total), **table}}


def import_seasons(zip_path: Path, seasons: list[int], force: bool = False) -> dict[int, int]:
    with zipfile.ZipFile(zip_path) as zf:
        races = {r["raceId"]: r for r in _read(zf, "races.csv")}
        drivers = {r["driverId"]: r for r in _read(zf, "drivers.csv")}
        wanted = {rid for rid, r in races.items() if int(r["year"]) in seasons}
        in_results: dict[str, set[str]] = defaultdict(set)
        with_laps: dict[str, set[str]] = defaultdict(set)
        for r in _read(zf, "results.csv"):
            in_results[r["raceId"]].add(r["driverId"])
            if r["laps"].isdigit() and int(r["laps"]) > 0:
                with_laps[r["raceId"]].add(r["driverId"])

        rows = []
        lap_drivers: dict[str, set[str]] = defaultdict(set)
        with zf.open(next(n for n in zf.namelist() if n.endswith("lap_times.csv"))) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                if row["raceId"] in wanted and row["milliseconds"].isdigit():
                    rows.append(row)
                    lap_drivers[row["raceId"]].add(row["driverId"])

        # Tours attribués à un pilote absent du résultat : réattribution 1 pour 1
        fix: dict[tuple[str, str], str] = {}
        for rid, ids in lap_drivers.items():
            extra = ids - in_results[rid]
            missing = with_laps[rid] - ids
            if len(extra) == 1 and len(missing) == 1:
                (wrong,), (right,) = extra, missing
                fix[(rid, wrong)] = right
                race = races[rid]
                print(f"correction {race['year']} manche {race['round']} : tours de "
                      f"{drivers[wrong]['driverRef']} -> {drivers[right]['driverRef']}")

        # laps[raceId][lap] -> [(position, driverRef, time)]
        laps: dict[str, dict[int, list]] = defaultdict(lambda: defaultdict(list))
        season_drivers: dict[int, set[str]] = defaultdict(set)
        for row in rows:
            rid = row["raceId"]
            did = fix.get((rid, row["driverId"]), row["driverId"])
            laps[rid][int(row["lap"])].append(
                (int(row["position"]), drivers[did]["driverRef"], _ms_to_text(int(row["milliseconds"])))
            )
            season_drivers[int(races[rid]["year"])].add(did)

    written: dict[int, int] = defaultdict(int)
    for rid, by_lap in laps.items():
        race = races[rid]
        season, rnd = int(race["year"]), int(race["round"])
        outdir = RAW / "jolpica" / "laps" / str(season) / f"r{rnd:02d}"
        if outdir.exists() and any(outdir.glob("*.json")) and not force:
            continue
        outdir.mkdir(parents=True, exist_ok=True)
        for old in outdir.glob("*.json"):
            old.unlink()
        total = sum(len(v) for v in by_lap.values())
        doc = _mr(
            f"racedata://{season}/{rnd}/laps", total,
            {"RaceTable": {"season": str(season), "round": str(rnd), "Races": [{
                "season": str(season), "round": str(rnd), "raceName": race["name"],
                "date": race["date"],
                "Laps": [
                    {"number": str(n), "Timings": [
                        {"driverId": ref, "position": str(pos), "time": t}
                        for pos, ref, t in sorted(by_lap[n])
                    ]}
                    for n in sorted(by_lap)
                ],
            }]}},
        )
        (outdir / "off00000.json").write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
        written[season] += 1

    for season, ids in season_drivers.items():
        dest = RAW / "jolpica" / f"drivers_{season}.json"
        # Saison laissée intacte (ex. 2025 depuis Jolpica) : on garde ses pilotes
        if not written.get(season) or (dest.exists() and not force):
            continue
        rows = [drivers[i] for i in sorted(ids)]
        doc = _mr(f"racedata://{season}/drivers", len(rows), {"DriverTable": {
            "season": str(season),
            "Drivers": [{
                "driverId": d["driverRef"], "givenName": d["forename"],
                "familyName": d["surname"], "dateOfBirth": d["dob"],
                "nationality": d["nationality"],
            } for d in rows],
        }})
        dest.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return dict(written)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seasons", default=f"{FIRST_SEASON}-2026", help="ex: 1982-2026 ou 1990,2010-2012")
    ap.add_argument("--zip", default=None, help="data.zip déjà téléchargé (sinon téléchargement)")
    ap.add_argument("--force", action="store_true", help="réécrit les manches déjà présentes")
    args = ap.parse_args()
    seasons = [s for s in sorted(rounds_of(args.seasons)) if s >= FIRST_SEASON]
    written = import_seasons(_zip_path(args.zip), seasons, args.force)
    for s in seasons:
        print(f"{s}: {written.get(s, 0)} manche(s) écrite(s)")


if __name__ == "__main__":
    main()
