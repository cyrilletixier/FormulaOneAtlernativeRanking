from __future__ import annotations

import argparse
import csv
import glob
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

import yaml
from elo.eras import ERAS, MIN_DRIVERS, MODERN_FROM, era_of


@dataclass(frozen=True)
class AgeAgg:
    total: float
    count: int
    drivers: int


def parse_iso_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value

    value = (value or "").strip()
    if not value:
        return None
    try:
        y, m, d = value.split("-", 2)
        return date(int(y), int(m), int(d))
    except Exception:
        return None


def compute_age_years(dob: date, on: date) -> int:
    years = on.year - dob.year
    if (on.month, on.day) < (dob.month, dob.day):
        years -= 1
    return years


def load_driver_birth_dates(yaml_dir: str) -> dict[str, date]:
    drivers_dir = os.path.join(yaml_dir, "drivers")
    out: dict[str, date] = {}
    for path in glob.glob(os.path.join(drivers_dir, "*.yml")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception:
            continue

        driver_id = (data.get("id") or "").strip()
        dob = parse_iso_date(data.get("dateOfBirth") or "")
        if driver_id and dob:
            out[driver_id] = dob

    return out


def iter_driver_csv_files(drivers_csv_dir: str) -> list[tuple[str, str]]:
    pattern = os.path.join(drivers_csv_dir, "*.csv")
    out = []
    for path in glob.glob(pattern):
        driver_id = os.path.splitext(os.path.basename(path))[0]
        out.append((driver_id, path))
    return out


def aggregate_elo_by_age(
    *,
    drivers_csv_dir: str,
    driver_id_to_dob: dict[str, date],
    min_age: int,
    max_age: int,
    modern_from: int = MODERN_FROM,
    min_drivers: int = MIN_DRIVERS,
) -> dict[tuple[str, int], AgeAgg]:
    """ELO moyen par (époque, âge) ; un point exige au moins min_drivers pilotes distincts."""
    totals: dict[tuple[str, int], float] = defaultdict(float)
    counts: dict[tuple[str, int], int] = defaultdict(int)
    drivers: dict[tuple[str, int], set[str]] = defaultdict(set)

    for driver_id, path in iter_driver_csv_files(drivers_csv_dir):
        dob = driver_id_to_dob.get(driver_id)
        if dob is None:
            continue

        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    d = parse_iso_date(row.get("date") or "")
                    if d is None:
                        continue

                    try:
                        elo_after = float(row.get("eloAfter") or "")
                    except Exception:
                        continue

                    age = compute_age_years(dob, d)
                    if age < min_age or age > max_age:
                        continue

                    key = (era_of(d.year, modern_from), age)
                    totals[key] += elo_after
                    counts[key] += 1
                    drivers[key].add(driver_id)
        except Exception:
            continue

    out: dict[tuple[str, int], AgeAgg] = {}
    for key, total in totals.items():
        n_drivers = len(drivers[key])
        if n_drivers >= min_drivers:
            out[key] = AgeAgg(total=total, count=counts[key], drivers=n_drivers)

    return out


def write_csv(out_file: str, agg: dict[tuple[str, int], AgeAgg]) -> None:
    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["era", "age", "meanElo", "nEntries", "nDrivers"])
        for era in ERAS:
            for age in sorted(a for e, a in agg if e == era):
                a = agg[(era, age)]
                w.writerow([era, age, f"{a.total / a.count:.6f}", a.count, a.drivers])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Calcule l'ELO moyen par âge à partir des CSV pilotes (docs/data/elo/drivers) et des dates de naissance f1db (drivers/*.yml)."
    )
    parser.add_argument(
        "--yaml-dir",
        default="../../data/f1db/src/data",
        help="Chemin vers f1db YAML (défaut: ../../data/f1db/src/data).",
    )
    parser.add_argument(
        "--drivers-csv-dir",
        default="../../docs/data/elo/drivers",
        help="Dossier contenant les CSV pilotes (défaut: ../../docs/data/elo/drivers).",
    )
    parser.add_argument(
        "--out",
        default="../../docs/data/elo/elo_by_age.csv",
        help="Fichier de sortie CSV (défaut: ../../docs/data/elo/elo_by_age.csv).",
    )
    parser.add_argument(
        "--min-age",
        type=int,
        default=15,
        help="Âge minimum (défaut: 15).",
    )
    parser.add_argument(
        "--max-age",
        type=int,
        default=55,
        help="Âge maximum (défaut: 55).",
    )
    parser.add_argument(
        "--modern-from",
        type=int,
        default=MODERN_FROM,
        help=f"Première saison de l'ère moderne (défaut: {MODERN_FROM}).",
    )
    parser.add_argument(
        "--min-drivers",
        type=int,
        default=MIN_DRIVERS,
        help=f"Pilotes distincts minimum pour publier un point (défaut: {MIN_DRIVERS}).",
    )

    args = parser.parse_args(argv)

    base_dir = os.getcwd()
    yaml_dir = args.yaml_dir
    drivers_csv_dir = args.drivers_csv_dir
    out_file = args.out

    if not os.path.isabs(yaml_dir):
        yaml_dir = os.path.normpath(os.path.join(base_dir, yaml_dir))
    if not os.path.isabs(drivers_csv_dir):
        drivers_csv_dir = os.path.normpath(os.path.join(base_dir, drivers_csv_dir))
    if not os.path.isabs(out_file):
        out_file = os.path.normpath(os.path.join(base_dir, out_file))

    if not os.path.isdir(drivers_csv_dir):
        raise SystemExit(f"Dossier introuvable: {drivers_csv_dir}")

    driver_id_to_dob = load_driver_birth_dates(yaml_dir)
    agg = aggregate_elo_by_age(
        drivers_csv_dir=drivers_csv_dir,
        driver_id_to_dob=driver_id_to_dob,
        min_age=args.min_age,
        max_age=args.max_age,
        modern_from=args.modern_from,
        min_drivers=args.min_drivers,
    )
    write_csv(out_file, agg)
    print(f"ELO moyen par âge généré: {out_file} ({len(agg)} points)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
