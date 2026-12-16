"""Transforme les données brutes (f1db YAML + Jolpica JSON) en CSV plats dans data/processed/.

Sources:
  - f1db: sous-module du repo voisin FormulaOneAtlernativeRanking
    (../FormulaOneAtlernativeRanking/data/f1db/src/data) ou data/raw/f1db/src/data,
    ou variable d'environnement F1DB_DATA (chemin vers le dossier src/data de f1db).
  - Jolpica: data/raw/jolpica/laps/2025/rXX/*.json (voir fetch_data.py).

Usage: python -m f1sim.prepare_data
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from .miniyaml import load as yload

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"


def f1db_data_dir() -> Path:
    env = os.environ.get("F1DB_DATA")
    if env:
        return Path(env)
    sibling = ROOT.parent / "FormulaOneAtlernativeRanking" / "data" / "f1db" / "src" / "data"
    if sibling.exists():
        return sibling
    gp_sibling = ROOT.parent.parent / "FormulaOneAtlernativeRanking" / "data" / "f1db" / "src" / "data"
    if gp_sibling.exists():  # layout ~/github/F1-simulation/2025 a cote du clone
        return gp_sibling
    inrepo = ROOT.parent / "data" / "f1db" / "src" / "data"  # simulateur dans le depot FormulaOneAtlernativeRanking
    if inrepo.exists():
        return inrepo
    gp_inrepo = ROOT.parent.parent / "data" / "f1db" / "src" / "data"  # F1-simulation/2025 dans le depot
    if gp_inrepo.exists():
        return gp_inrepo
    local = RAW / "f1db" / "src" / "data"
    if local.exists():
        return local
    raise FileNotFoundError(
        "f1db introuvable: définis F1DB_DATA, ou place ce dossier à côté du clone "
        "FormulaOneAtlernativeRanking, ou copie data/raw/f1db ici")


def _yopt(path: Path) -> list:
    """Fichier f1db facultatif : absent pour certaines saisons (arrêts aux stands
    avant 1995, qualifs sprint 2021-2022...) -> liste vide."""
    if not path.exists():
        return []
    return yload(path.read_text(encoding="utf-8")) or []


def mmss_to_s(v) -> float | None:
    """'1:22.167' -> 82.167 ; '13.341' -> 13.341 ; None/vide -> None."""
    if v is None:
        return None
    v = str(v).strip()
    if v == "":
        return None
    parts = v.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except ValueError:
        return None


def gap_to_s(v) -> float | None:
    """'+5.123' ou 'LAP' ou '1:02.3' -> secondes (ou None)."""
    if v is None:
        return None
    v = str(v).strip()
    if v in ("", "LAP", "LAPS"):
        return None
    if v.startswith("+"):
        v = v[1:]
    return mmss_to_s(v)


def rounds_of(spec) -> set[int]:
    """'1-24' ou ['1-5','19'] -> {1..24}."""
    out = set()
    if spec is None:
        return out
    if isinstance(spec, list):
        for s in spec:
            out |= rounds_of(s)
        return out
    for part in str(spec).split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out |= set(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    data = f1db_data_dir()
    SEASON = os.environ.get("F1SIM_SEASON", "2025")
    season = data / "seasons" / SEASON
    races_dir = season / "races"

    # ---------- races ----------
    race_rows = []
    for rd in sorted(races_dir.iterdir()):
        if not rd.is_dir():
            continue
        r = yload((rd / "race.yml").read_text(encoding="utf-8"))
        sprint = 1 if (rd / "sprint-race-results.yml").exists() else 0
        sprint_laps = ""
        if sprint:
            sres = yload((rd / "sprint-race-results.yml").read_text(encoding="utf-8")) or []
            sprint_laps = max((int(x.get("laps") or 0) for x in sres), default=0)
        race_rows.append({
            "round": r["round"], "race_dir": rd.name, "circuit_id": r["circuitId"],
            "circuit_type": r.get("circuitType"), "course_length_km": r.get("courseLength"),
            "laps": r.get("laps"), "sprint": sprint, "sprint_laps": sprint_laps,
            "date": r.get("date"),
        })
    races = pd.DataFrame(race_rows).sort_values("round")
    races.to_csv(PROC / "races.csv", index=False)

    # ---------- entrants ----------
    entrants_yml = yload((season / "entrants.yml").read_text(encoding="utf-8")) or []
    ent_rows = []
    for e in entrants_yml:
        # Un engagé peut changer de châssis ou de moteur en cours de saison
        # (liste « constructors: », fréquente avant 1996), et un pilote seul
        # peut être décrit directement (driverId/rounds sans liste « drivers: »).
        for block in e.get("constructors") or [e]:
            ctor = block["constructorId"]
            eng = block.get("engineManufacturerId")
            drivers_ = block.get("drivers") or (
                [{"driverId": block["driverId"], "rounds": block.get("rounds")}]
                if block.get("driverId") else [])
            for d in drivers_:
                if d.get("testDriver"):
                    continue
                for rnd in sorted(rounds_of(d.get("rounds"))):
                    ent_rows.append({"round": rnd, "driver_id": d["driverId"],
                                     "constructor_id": ctor, "engine_id": eng})
    entrants = pd.DataFrame(ent_rows)
    entrants.to_csv(PROC / "entrants.csv", index=False)

    # ---------- circuits ----------
    circ_rows = []
    for cf in sorted((data / "circuits").glob("*.yml")):
        c = yload(cf.read_text(encoding="utf-8"))
        circ_rows.append({"circuit_id": c["id"], "name": c.get("name"),
                          "country_id": c.get("countryId"), "length_km": c.get("length")})
    pd.DataFrame(circ_rows).to_csv(PROC / "circuits.csv", index=False)

    # ---------- par manche ----------
    q_rows, g_rows, res_rows, pit_rows, fl_rows = [], [], [], [], []
    sq_rows, sg_rows, sres_rows = [], [], []
    for _, race in races.iterrows():
        rnd = int(race["round"])
        rd = races_dir / race["race_dir"]
        for x in _yopt(rd / "qualifying-results.yml"):
            qs = [mmss_to_s(x.get(k)) for k in ("q1", "q2", "q3")]
            qs = [q for q in qs if q is not None]
            q_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                           "constructor_id": x.get("constructorId"),
                           "q1_s": mmss_to_s(x.get("q1")), "q2_s": mmss_to_s(x.get("q2")),
                           "q3_s": mmss_to_s(x.get("q3")), "best_s": min(qs) if qs else None})
        for x in _yopt(rd / "starting-grid-positions.yml"):
            g_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                           "constructor_id": x.get("constructorId"),
                           "grid_position": x["position"],
                           "grid_penalty": x.get("gridPenalty") or 0,
                           "quali_time_s": mmss_to_s(x.get("time"))})
        for x in yload((rd / "race-results.yml").read_text(encoding="utf-8")) or []:
            reason = x.get("reasonRetired") or ""
            res_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                             "constructor_id": x.get("constructorId"),
                             "engine_id": x.get("engineManufacturerId"),
                             "grid_position": x.get("gridPosition"), "laps": x.get("laps"),
                             "points": x.get("points") or 0,
                             "time": x.get("time"), "gap_s": gap_to_s(x.get("gap")),
                             "interval_s": gap_to_s(x.get("interval")),
                             "retired": 1 if reason else 0, "retired_reason": reason})
        for x in _yopt(rd / "pit-stops.yml"):
            pit_rows.append({"round": rnd, "driver_id": x["driverId"], "stop": x.get("stop"),
                             "lap": x.get("lap"), "duration_s": mmss_to_s(x.get("time"))})
        for x in _yopt(rd / "fastest-laps.yml"):
            fl_rows.append({"round": rnd, "position": x.get("position"), "driver_id": x["driverId"],
                            "lap": x.get("lap"), "time_s": mmss_to_s(x.get("time"))})
        if int(race["sprint"]) == 1:
            for x in _yopt(rd / "sprint-qualifying-results.yml"):
                qs = [mmss_to_s(x.get(k)) for k in ("q1", "q2", "q3") if mmss_to_s(x.get(k))]
                sq_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                                "constructor_id": x.get("constructorId"), "best_s": min(qs) if qs else None})
            for x in _yopt(rd / "sprint-starting-grid-positions.yml"):
                sg_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                                "grid_position": x["position"], "quali_time_s": mmss_to_s(x.get("time"))})
            for x in yload((rd / "sprint-race-results.yml").read_text(encoding="utf-8")) or []:
                reason = x.get("reasonRetired") or ""
                sres_rows.append({"round": rnd, "position": x["position"], "driver_id": x["driverId"],
                                  "constructor_id": x.get("constructorId"), "laps": x.get("laps"),
                                  "points": x.get("points") or 0, "gap_s": gap_to_s(x.get("gap")),
                                  "retired": 1 if reason else 0, "retired_reason": reason})

    # Pilotes ayant couru mais marqués « pilote d'essai » dans entrants.yml
    # (ex. Yamamoto et Klien chez HRT en 2010) : on les reprend des résultats.
    known = set(zip(entrants["round"], entrants["driver_id"])) if len(entrants) else set()
    extra = [{"round": r["round"], "driver_id": r["driver_id"],
              "constructor_id": r["constructor_id"], "engine_id": r["engine_id"]}
             for r in res_rows if (r["round"], r["driver_id"]) not in known]
    if extra:
        entrants = pd.concat([entrants, pd.DataFrame(extra)], ignore_index=True)
        entrants.to_csv(PROC / "entrants.csv", index=False)

    pd.DataFrame(q_rows).to_csv(PROC / "qualifying.csv", index=False)
    pd.DataFrame(g_rows).to_csv(PROC / "grid.csv", index=False)
    pd.DataFrame(res_rows).to_csv(PROC / "results.csv", index=False)
    pd.DataFrame(pit_rows, columns=["round", "driver_id", "stop", "lap", "duration_s"]).to_csv(PROC / "pitstops.csv", index=False)
    pd.DataFrame(fl_rows, columns=["round", "position", "driver_id", "lap", "time_s"]).to_csv(PROC / "fastest_laps.csv", index=False)
    pd.DataFrame(sq_rows, columns=["round", "position", "driver_id", "constructor_id", "best_s"]).to_csv(PROC / "sprint_qualifying.csv", index=False)
    pd.DataFrame(sg_rows, columns=["round", "position", "driver_id", "grid_position", "quali_time_s"]).to_csv(PROC / "sprint_grid.csv", index=False)
    pd.DataFrame(sres_rows).to_csv(PROC / "sprint_results.csv", index=False)

    # ---------- classements reels ----------
    ds = yload((season / "driver-standings.yml").read_text(encoding="utf-8")) or []
    pd.DataFrame([{"position": x.get("position"), "driver_id": x["driverId"],
                   "points": x.get("points")} for x in ds]).to_csv(
        PROC / "real_driver_standings.csv", index=False)
    cs = yload((season / "constructor-standings.yml").read_text(encoding="utf-8")) or []
    pd.DataFrame([{"position": x.get("position"), "constructor_id": x["constructorId"],
                   "points": x.get("points")} for x in cs]).to_csv(
        PROC / "real_constructor_standings.csv", index=False)

    # ---------- temps au tour Jolpica ----------
    import unicodedata

    def _fid(given: str, family: str) -> str:
        s = (given + "-" + family).lower().replace(" ", "-")
        return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()

    # alias jolpica -> id f1db quand le nom ne suffit pas
    ALIASES = {
        "carlos-sainz": "carlos-sainz-jr",
        "andrea-kimi-antonelli": "kimi-antonelli",
        # saisons importées depuis RaceData (1982-2026)
        "jerome-d'ambrosio": "jerome-dambrosio",
        "jyrki-jarvilehto": "jj-lehto",
        "massimiliano-papis": "max-papis",
        "nelson-piquet-jr.": "nelson-piquet-jr",
        "alessandro-zanardi": "alex-zanardi",
    }
    drv_map = {}
    drv_file = RAW / "jolpica" / f"drivers_{SEASON}.json"
    if not drv_file.exists():
        drv_file = RAW / "jolpica" / "drivers.json"
    if drv_file.exists():
        d = json.loads(drv_file.read_text(encoding="utf-8"))
        for dr in d["MRData"]["DriverTable"]["Drivers"]:
            fid = _fid(dr.get("givenName", ""), dr.get("familyName", ""))
            drv_map[dr["driverId"]] = ALIASES.get(fid, fid)

    if drv_map:
        names = {}
        for dr in d["MRData"]["DriverTable"]["Drivers"]:
            fid = drv_map.get(dr["driverId"], _fid(dr.get("givenName", ""), dr.get("familyName", "")))
            names[fid] = {"driver_id": fid, "given_name": dr.get("givenName", ""),
                          "family_name": dr.get("familyName", "")}
        pd.DataFrame(names.values()).to_csv(PROC / "drivers_names.csv", index=False)

    lap_rows = []
    laps_root = RAW / "jolpica" / "laps" / SEASON
    totals = {}
    for rd_dir in sorted(laps_root.iterdir()):
        if not rd_dir.is_dir():
            continue
        rnd = int(rd_dir.name[1:])
        pages = sorted(list(rd_dir.glob("off*.json")) + list(rd_dir.glob("p*.json")))
        for p in pages:
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            races_ = doc["MRData"]["RaceTable"]["Races"]
            if not races_:
                continue
            totals[str(rnd)] = int(doc["MRData"].get("total", 0))
            for lap in races_[0]["Laps"]:
                for t in lap["Timings"]:
                    did = drv_map.get(t["driverId"], t["driverId"])
                    lap_rows.append({"round": rnd, "lap": int(lap["number"]),
                                     "driver_id": did, "position": int(t["position"]),
                                     "time_s": mmss_to_s(t["time"])})
    laps = pd.DataFrame(lap_rows).drop_duplicates(
        subset=["round", "lap", "driver_id", "position"]).sort_values(
        ["round", "lap", "position"]).reset_index(drop=True)
    (RAW / "jolpica" / f"laps_totals_{SEASON}.json").write_text(json.dumps(totals, indent=2),
                                                            encoding="utf-8")

    # ---------- flags des tours ----------
    pits = pd.read_csv(PROC / "pitstops.csv")
    pit_laps = {}
    for r in pits.itertuples():
        pit_laps.setdefault((int(r.round), r.driver_id), set()).add(int(r.lap))
    med = laps.groupby(["round", "driver_id"])["time_s"].transform("median")
    laps["_slow"] = (laps["time_s"] > med + 4).astype(int)
    sc_lap = laps.groupby(["round", "lap"])["_slow"].mean()
    laps["is_sc"] = [1 if sc_lap.get((r, l), 0) > 0.5 else 0
                     for r, l in zip(laps["round"], laps["lap"])]
    laps["is_lap1"] = (laps["lap"] == 1).astype(int)
    laps["is_pit_in"] = [1 if l in pit_laps.get((r, d), set()) else 0
                         for r, d, l in zip(laps["round"], laps["driver_id"], laps["lap"])]
    laps["is_pit_out"] = [1 if (l - 1) in pit_laps.get((r, d), set()) else 0
                          for r, d, l in zip(laps["round"], laps["driver_id"], laps["lap"])]
    ages = []
    for (r, d), grp in laps.groupby(["round", "driver_id"]):
        pl = sorted(pit_laps.get((r, d), set()))
        last = 0
        for l in sorted(grp["lap"].unique()):
            if l in pl:
                last = l
            ages.append((int(r), d, int(l), int(l) - last))
    age_map = {(r, d, l): a for r, d, l, a in ages}
    laps["tyre_age"] = [age_map.get((r, d, l), 1) for r, d, l in
                        zip(laps["round"], laps["driver_id"], laps["lap"])]
    laps.to_csv(PROC / "lap_flags.csv", index=False)
    laps.drop(columns=["is_sc", "is_lap1", "is_pit_in", "is_pit_out", "tyre_age", "_slow"]).to_csv(
        PROC / "laps.csv", index=False)

    print(f"OK: {len(races)} manches, {len(entrants)} engagements, {len(laps)} temps au tour "
          f"-> {PROC}")


if __name__ == "__main__":
    main()
