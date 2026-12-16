"""Statistiques par saison : âge moyen et expérience moyenne des pilotes au départ.

Pour chaque départ de Grand Prix (non-qualifiés et non-partants exclus) :
- âge du pilote le jour de la course ;
- expérience = nombre de Grands Prix déjà disputés avant cette course.
Les moyennes de la saison portent sur l'ensemble de ses départs.

Usage (depuis src/scripts) :
    python3 generate_stats_age_experience.py [--yaml-dir ...] [--out ...]
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict

from elo.f1db_io import get_available_years, iter_races, load_race_data
from elo.ranking import dedupe_best_by_driver
from generate_elo_by_age import compute_age_years, load_driver_birth_dates, parse_iso_date

NOT_STARTED = {"DNQ", "DNPQ", "DNS"}


def compute_season_stats(yaml_dir: str) -> list[dict[str, object]]:
    dob = load_driver_birth_dates(yaml_dir)
    starts: dict[str, int] = defaultdict(int)
    seasons: dict[int, dict[str, object]] = {}

    years = [int(y) for y in get_available_years(yaml_dir)]
    for meta in iter_races(yaml_dir, years):
        race_date = parse_iso_date(meta.date)
        s = seasons.setdefault(
            meta.year,
            {"age_sum": 0, "age_n": 0, "exp_sum": 0, "n": 0, "drivers": set(), "races": 0},
        )
        entries = [
            e
            for e in dedupe_best_by_driver(load_race_data(yaml_dir, meta).entries)
            if e.position_raw.strip().upper() not in NOT_STARTED
        ]
        if not entries:
            continue
        s["races"] += 1
        for e in entries:
            d = e.driver_id
            if race_date is not None and d in dob:
                s["age_sum"] += compute_age_years(dob[d], race_date)
                s["age_n"] += 1
            s["exp_sum"] += starts[d]
            s["n"] += 1
            s["drivers"].add(d)
            starts[d] += 1

    out = []
    for year in sorted(seasons):
        s = seasons[year]
        if not s["n"]:
            continue
        out.append(
            {
                "year": year,
                "meanAge": round(s["age_sum"] / s["age_n"], 2) if s["age_n"] else "",
                "meanExperience": round(s["exp_sum"] / s["n"], 2),
                "nDrivers": len(s["drivers"]),
                "nRaces": s["races"],
            }
        )
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--yaml-dir", default="../../data/f1db/src/data")
    parser.add_argument("--out", default="../../docs/data/stats/age_experience.csv")
    args = parser.parse_args(argv)

    rows = compute_season_stats(args.yaml_dir)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=["year", "meanAge", "meanExperience", "nDrivers", "nRaces"]
        )
        w.writeheader()
        w.writerows(rows)
    print(f"Statistiques âge et expérience générées : {args.out} ({len(rows)} saisons)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
