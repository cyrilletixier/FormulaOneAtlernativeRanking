"""Compare des variantes de l'ELO pilotes sur leur pouvoir prédictif.

Pour chaque course, l'ELO d'avant course prédit chaque duel entre deux pilotes.
On mesure la log-loss (plus bas = meilleur) et le taux de bons pronostics.
L'ELO ne regarde jamais le futur : c'est une évaluation hors échantillon.

Le jeu de test est le même pour toutes les variantes : les duels entre pilotes
qui ne sont pas sortis sur casse mécanique (les duels « réels »).

Usage (depuis src/scripts) :
    python3 evaluate_elo_variants.py [--yaml-dir ...] [--output fichier.csv]
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass, field, replace
from datetime import date

from elo.driver_elo import DriverEloParams, DriverEloState, step_race
from elo.elo_math import expected_score
from elo.f1db_io import get_available_years, iter_races, load_race_data
from elo.ranking import RaceEntry, classify_dnf, dedupe_best_by_driver, outcome, rank_entries

# Définition fixe d'un « retour d'absence » pour le sous-ensemble de test,
# indépendante des réglages des variantes
RETURN_GAP_DAYS = 240
RETURN_WINDOW_RACES = 10

BASE = DriverEloParams()

VARIANTS: dict[str, DriverEloParams] = {
    "actuel (casse exclue, ELO figé)": BASE,
    "casse poids 0,25": replace(BASE, mechanical_dnf_weight=0.25),
    "casse poids 0,5": replace(BASE, mechanical_dnf_weight=0.5),
    "casse poids 0,5 x part de course": replace(
        BASE, mechanical_dnf_weight=0.5, mechanical_dnf_weight_by_laps=True
    ),
    "casse poids 1 (tout compte)": replace(BASE, mechanical_dnf_weight=1.0),
    "absence : dérive 15 %/an": replace(BASE, absence_min_days=240, absence_decay_per_year=0.15),
    "absence : dérive 30 %/an": replace(BASE, absence_min_days=240, absence_decay_per_year=0.30),
    "retour : K x2 sur 8 courses": replace(
        BASE, absence_min_days=240, return_k_boost=2.0, return_k_races=8
    ),
    "retour : K x3 sur 8 courses": replace(
        BASE, absence_min_days=240, return_k_boost=3.0, return_k_races=8
    ),
    "retour : K x4 sur 12 courses": replace(
        BASE, absence_min_days=240, return_k_boost=4.0, return_k_races=12
    ),
    "absence : dérive 15 %/an + K x2": replace(
        BASE,
        absence_min_days=240,
        absence_decay_per_year=0.15,
        return_k_boost=2.0,
        return_k_races=8,
    ),
}


@dataclass
class Score:
    loss: float = 0.0
    n: int = 0
    correct: float = 0.0
    decided: int = 0
    per_race: list[float] = field(default_factory=list)

    def add_race(self, loss: float, n: int, correct: float, decided: int) -> None:
        self.loss += loss
        self.n += n
        self.correct += correct
        self.decided += decided
        self.per_race.append(loss)


def logloss(p: float, o: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(o * math.log(p) + (1 - o) * math.log(1 - p))


def load_all(yaml_dir: str) -> list[tuple[str, int, list[RaceEntry]]]:
    years = [int(y) for y in get_available_years(yaml_dir)]
    out = []
    for meta in iter_races(yaml_dir, years):
        entries = dedupe_best_by_driver(load_race_data(yaml_dir, meta).entries)
        out.append((meta.date, meta.year, entries))
    return out


def return_flags(races: list[tuple[str, int, list[RaceEntry]]]) -> list[set[str]]:
    """Pour chaque course, pilotes dans leurs N premières courses après une absence."""
    last: dict[str, date] = {}
    left: dict[str, int] = {}
    flags = []
    for date_str, _, entries in races:
        d = date.fromisoformat(date_str[:10])
        current = set()
        for e in entries:
            prev = last.get(e.driver_id)
            if prev is not None and (d - prev).days >= RETURN_GAP_DAYS:
                left[e.driver_id] = RETURN_WINDOW_RACES
            if left.get(e.driver_id, 0) > 0:
                current.add(e.driver_id)
                left[e.driver_id] -= 1
            last[e.driver_id] = d
        flags.append(current)
    return flags


SUBSETS = ("tout", "depuis 1980", "retours d'absence")


def evaluate(races, flags, params: DriverEloParams) -> dict[str, Score]:
    state = DriverEloState()
    scores = {s: Score() for s in SUBSETS}
    for (date_str, year, entries), returning in zip(races, flags, strict=True):
        real = [
            e for e in entries if classify_dnf(e.position_raw, e.reason_retired) != "mechanical_dnf"
        ]
        test = rank_entries(real)
        step = step_race(state, entries, date_str, params)
        before = step.before

        acc = {s: [0.0, 0, 0.0, 0] for s in SUBSETS}
        for i in range(len(test)):
            a = test[i]
            da = a.entry.driver_id
            for j in range(i + 1, len(test)):
                b = test[j]
                db = b.entry.driver_id
                p = expected_score(before[da], before[db], scale=params.scale)
                o = outcome(a, b)
                ll = logloss(p, o)
                ok = (1.0 if (p > 0.5) == (o > 0.5) else 0.0) if o != 0.5 and p != 0.5 else None
                targets = ["tout"]
                if year >= 1980:
                    targets.append("depuis 1980")
                if da in returning or db in returning:
                    targets.append("retours d'absence")
                for t in targets:
                    acc[t][0] += ll
                    acc[t][1] += 1
                    if ok is not None:
                        acc[t][2] += ok
                        acc[t][3] += 1
        for s in SUBSETS:
            scores[s].add_race(*acc[s])
    return scores


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--yaml-dir", default="../../data/f1db/src/data")
    parser.add_argument("--output", default=None, help="CSV de résultats (optionnel)")
    parser.add_argument("--k", type=float, default=None, help="K commun à toutes les variantes")
    args = parser.parse_args(argv)
    variants = VARIANTS
    if args.k is not None:
        variants = {name: replace(p, k=args.k) for name, p in VARIANTS.items()}

    races = load_all(args.yaml_dir)
    flags = return_flags(races)
    results = {name: evaluate(races, flags, p) for name, p in variants.items()}
    base = results[next(iter(variants))]

    rows = []
    for name, scores in results.items():
        for s in SUBSETS:
            sc, b = scores[s], base[s]
            diffs = [x - y for x, y in zip(sc.per_race, b.per_race, strict=True)]
            mean = sum(diffs) / sc.n
            var = sum((d - sum(diffs) / len(diffs)) ** 2 for d in diffs) / max(1, len(diffs) - 1)
            se = math.sqrt(len(diffs) * var) / sc.n
            rows.append(
                {
                    "variante": name,
                    "sous_ensemble": s,
                    "duels": sc.n,
                    "logloss": round(sc.loss / sc.n, 5),
                    "gain_vs_actuel_pct": round(-100 * mean / (b.loss / b.n), 3),
                    "z": round(-mean / se, 2) if se > 0 else 0.0,
                    "bons_pronostics_pct": round(100 * sc.correct / sc.decided, 2),
                }
            )

    for s in SUBSETS:
        print(f"\n== {s} ==")
        print(f"{'variante':38} {'log-loss':>9} {'gain %':>8} {'z':>6} {'bons %':>7}")
        for r in rows:
            if r["sous_ensemble"] != s:
                continue
            print(
                f"{r['variante']:38} {r['logloss']:9.5f} {r['gain_vs_actuel_pct']:8.3f} "
                f"{r['z']:6.2f} {r['bons_pronostics_pct']:7.2f}"
            )

    if args.output:
        with open(args.output, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
