from __future__ import annotations

import argparse
import csv
import glob
import os
import sys
from collections import defaultdict
from dataclasses import dataclass

from elo.eras import ERAS, MIN_DRIVERS, MODERN_FROM, era_of


@dataclass(frozen=True)
class RaceCountAgg:
    total: float
    count: int


def iter_driver_csv_files(drivers_csv_dir: str) -> list[tuple[str, str]]:
    pattern = os.path.join(drivers_csv_dir, "*.csv")
    out = []
    for path in glob.glob(pattern):
        driver_id = os.path.splitext(os.path.basename(path))[0]
        out.append((driver_id, path))
    return out


def aggregate_elo_by_race_count(
    *,
    drivers_csv_dir: str,
    min_entries: int = MIN_DRIVERS,
    modern_from: int = MODERN_FROM,
) -> dict[tuple[str, int], RaceCountAgg]:
    """ELO moyen par (époque, n-ième course) ; l'époque est celle de la course."""
    totals: dict[tuple[str, int], float] = defaultdict(float)
    counts: dict[tuple[str, int], int] = defaultdict(int)

    for _, path in iter_driver_csv_files(drivers_csv_dir):
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                rows = []
                for row in reader:
                    try:
                        elo_after = float(row.get("eloAfter") or "")
                    except Exception:
                        continue
                    try:
                        sort_key = int(row.get("careerRaceNumber") or 0)
                    except Exception:
                        sort_key = 0
                    try:
                        year = int(row.get("year") or str(row.get("date") or "")[:4])
                    except Exception:
                        continue
                    rows.append((sort_key, elo_after, year))

            rows.sort(key=lambda item: item[0])
            for race_index, (_, elo_after, year) in enumerate(rows, start=1):
                key = (era_of(year, modern_from), race_index)
                totals[key] += elo_after
                counts[key] += 1
        except Exception:
            continue

    out: dict[tuple[str, int], RaceCountAgg] = {}
    for key, total in totals.items():
        c = counts[key]
        if c >= min_entries:
            out[key] = RaceCountAgg(total=total, count=c)

    return out


def write_csv(out_file: str, agg: dict[tuple[str, int], RaceCountAgg]) -> None:
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        # Une ligne par pilote et par course : nEntries = nombre de pilotes
        w.writerow(["era", "raceCount", "meanElo", "nEntries", "nDrivers"])
        for era in ERAS:
            for race_count in sorted(r for e, r in agg if e == era):
                a = agg[(era, race_count)]
                w.writerow([era, race_count, f"{a.total / a.count:.6f}", a.count, a.count])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Calcule l'ELO moyen par nombre de courses disputées à partir des CSV pilotes (docs/data/elo/drivers)."
    )
    parser.add_argument(
        "--drivers-csv-dir",
        default="../../docs/data/elo/drivers",
        help="Dossier contenant les CSV pilotes (défaut: ../../docs/data/elo/drivers).",
    )
    parser.add_argument(
        "--out",
        default="../../docs/data/elo/elo_by_races.csv",
        help="Fichier de sortie CSV (défaut: ../../docs/data/elo/elo_by_races.csv).",
    )
    parser.add_argument(
        "--min-entries",
        type=int,
        default=MIN_DRIVERS,
        help=f"Nombre minimum de pilotes ayant atteint ce nombre de courses (défaut: {MIN_DRIVERS}).",
    )
    parser.add_argument(
        "--modern-from",
        type=int,
        default=MODERN_FROM,
        help=f"Première saison de l'ère moderne (défaut: {MODERN_FROM}).",
    )

    args = parser.parse_args(argv)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    drivers_csv_dir = args.drivers_csv_dir
    out_file = args.out

    if not os.path.isabs(drivers_csv_dir):
        drivers_csv_dir = os.path.normpath(os.path.join(script_dir, drivers_csv_dir))
    if not os.path.isabs(out_file):
        out_file = os.path.normpath(os.path.join(script_dir, out_file))

    if not os.path.isdir(drivers_csv_dir):
        raise SystemExit(f"Dossier introuvable: {drivers_csv_dir}")

    agg = aggregate_elo_by_race_count(
        drivers_csv_dir=drivers_csv_dir,
        min_entries=args.min_entries,
        modern_from=args.modern_from,
    )
    write_csv(out_file, agg)
    print(f"ELO moyen par nombre de courses généré: {out_file} ({len(agg)} paliers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
