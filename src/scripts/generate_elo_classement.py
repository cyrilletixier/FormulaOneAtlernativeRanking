"""Résume les CSV ELO par pilote en un classement unique (pic ELO)."""

from __future__ import annotations

import csv
import json
import os

HEADER = ["driverId", "name", "peakElo", "peakYear", "lastElo", "races", "firstYear", "lastYear"]


def summarize(rows: list[dict[str, str]]) -> dict[str, object] | None:
    """Résumé d'une carrière à partir des lignes chronologiques d'un pilote."""
    if not rows:
        return None
    peak = max(rows, key=lambda r: float(r["eloAfter"]))
    return {
        "peakElo": f"{float(peak['eloAfter']):.2f}",
        "peakYear": peak["year"],
        "lastElo": f"{float(rows[-1]['eloAfter']):.2f}",
        "races": len(rows),
        "firstYear": rows[0]["year"],
        "lastYear": rows[-1]["year"],
    }


def generate(elo_dir: str) -> int:
    with open(os.path.join(elo_dir, "index.json"), encoding="utf-8") as f:
        drivers = json.load(f)["drivers"]

    ranking = []
    for driver in drivers:
        path = os.path.join(elo_dir, "drivers", f"{driver['id']}.csv")
        if not os.path.exists(path):
            continue
        with open(path, newline="", encoding="utf-8") as f:
            summary = summarize(list(csv.DictReader(f)))
        if summary:
            ranking.append({"driverId": driver["id"], "name": driver["name"], **summary})

    ranking.sort(key=lambda r: (-float(r["peakElo"]), r["name"]))

    with open(os.path.join(elo_dir, "classement.csv"), "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ranking)
    return len(ranking)


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print(f"{generate(os.path.join(root, 'docs', 'data', 'elo'))} pilotes classés.")
