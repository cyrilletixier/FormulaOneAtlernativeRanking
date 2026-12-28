"""Cartes de performance par saison (pilotes et écuries), à partir de la simulation.

Pour chaque saison S disposant de `simulations/<S>/season_sim.json` et de
`simulations/<S>/params/`, on produit un JSON consommé par la page `docs/cards.html` :
  - six indicateurs par carte, chacun noté sur 20 ;
  - une note globale (moyenne des six) et un niveau lisible (Élite, Très bon...) ;
  - les points simulés moyens (et, pour les pilotes, la chance de titre) ;
  - l'écurie de chaque pilote, prise dans les engagements f1db de la saison.

Méthode de notation (identique pour tous les indicateurs) :
  z = (valeur - moyenne de la saison) / écart-type de la saison, signé pour que
  « plus haut = meilleur » (les indicateurs où « bas = mieux » sont inversés).
  note = clip(10 + 4 * z, 0, 20). Une note de 10 = moyenne de la saison,
  chaque écart-type vaut 4 points. Les notes sont donc relatives à la saison.

Usage (depuis simulations/) :
    python -m f1sim.cards                      # toutes les saisons disponibles
    python -m f1sim.cards --seasons 2020-2025
"""
from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import math
from pathlib import Path

from .miniyaml import load as yload
from .prepare_data import f1db_data_dir, rounds_of

ROOT = Path(__file__).resolve().parents[2]          # simulations/
REPO = ROOT.parent                                    # dépôt FormulaOneAtlernativeRanking
OUT_DIR = REPO / "docs" / "data" / "cards"

# Indicateurs : (clé, libellé, champ des paramètres, vrai si « plus haut = meilleur », aide)
DRIVER_INDICATORS = [
    ("rythme", "Rythme course", "pace_race_s", False,
     "Écart de rythme en course, hors voiture (plus rapide = meilleure note)."),
    ("qualif", "Qualifications", "pace_quali_s", False,
     "Écart de rythme sur un tour lancé."),
    ("regularite", "Régularité", "consistency_s", False,
     "Dispersion des temps en course : plus c'est stable, mieux c'est."),
    ("pneus", "Gestion des pneus", "tyre_mgmt", False,
     "Vitesse de dégradation des pneus : plus elle est faible, mieux c'est."),
    ("depassements", "Dépassements", "overtake_skill", True,
     "Places gagnées entre la grille et l'arrivée, corrigées de la position de départ."),
    ("fiabilite", "Fiabilité", "dnf_rate", False,
     "Taux d'abandon de la saison."),
]

CAR_INDICATORS = [
    ("rythme", "Rythme course", None, False,
     "Rythme du châssis et du moteur en course."),
    ("qualif", "Qualifications", "quali_pace_s", False,
     "Rythme de la voiture sur un tour lancé."),
    ("developpement", "Développement", "dev_per_round_s", False,
     "Progression de la voiture au fil de la saison."),
    ("fiabilite", "Fiabilité", "dnf_rate_mechanical", False,
     "Taux d'abandon mécanique (hors accidents liés au pilote)."),
    ("stands", "Arrêts au stand", "pit_crew_factor", False,
     "Rapidité de l'équipe lors des arrêts."),
    ("strategie", "Stratégie", "strategy_skill", True,
     "Qualité des choix de stratégie (longueur des relais)."),
]

# Couleurs d'écurie connues ; les autres reçoivent une couleur stable dérivée de leur identifiant.
TEAM_COLORS = {
    "mercedes": "#27F4D2", "ferrari": "#E8002D", "red-bull": "#3671C6", "mclaren": "#FF8000",
    "alpine": "#0093CC", "aston-martin": "#229971", "williams": "#64C4FF", "haas": "#B6BABD",
    "sauber": "#52E252", "kick-sauber": "#52E252", "alphatauri": "#5E8FAA", "racing-bulls": "#6692FF",
    "rb": "#6692FF", "toro-rosso": "#469BFF", "renault": "#FFF500", "force-india": "#F596C8",
    "racing-point": "#F596C8", "lotus-f1": "#FFB800", "toyota": "#CC0000", "honda": "#CC0000",
    "brawn": "#C8F000", "bar": "#B0B0B0", "jordan": "#F5D30B", "benetton": "#2DBE5B",
    "tyrrell": "#1E4E9A", "minardi": "#FFD400", "footwork": "#1F4D8F", "ligier": "#0057B8",
}


def team_color(team_id: str) -> str:
    if team_id in TEAM_COLORS:
        return TEAM_COLORS[team_id]
    h = int(hashlib.md5(team_id.encode("utf-8")).hexdigest()[:6], 16) / 0xFFFFFF
    r, g, b = colorsys.hls_to_rgb(h, 0.55, 0.6)
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))


def level_label(note: float) -> str:
    if note >= 16:
        return "Élite"
    if note >= 13:
        return "Très bon"
    if note >= 10:
        return "Bon"
    if note >= 7:
        return "Moyen"
    return "Fragile"


def indicator_notes(values: dict[str, float], higher_better: bool) -> dict[str, float]:
    """Notes sur 20 pour un indicateur, une valeur par entité (pilote ou écurie)."""
    if not values:
        return {}
    vals = list(values.values())
    mean = sum(vals) / len(vals)
    std = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
    out = {}
    for k, v in values.items():
        z = 0.0 if std == 0 else (v - mean) / std
        if not higher_better:
            z = -z
        out[k] = round(min(20.0, max(0.0, 10.0 + 4.0 * z)), 1)
    return out


SMALL_SAMPLE_RACES = 10  # en dessous, la carte est marquée « peu de courses »


def build_cards(params_drivers: dict, params_cars: dict, sim: dict, validation: dict,
                lineup: dict[str, str], names: dict[str, str], careers: dict | None = None) -> dict:
    """Assemble les cartes pilotes et écuries d'une saison (fonction pure, testable).

    `careers` (params/careers.json) donne le nombre de courses de chaque pilote. Les notes
    pilotes utilisent déjà les valeurs retenues (observé tiré vers la valeur probable quand
    le pilote a peu couru), et la carte signale l'échantillon réduit.
    """
    career_drivers = (careers or {}).get("drivers", {})
    # ----- pilotes -----
    driver_cards = []
    raw_by_ind = {}
    for key, _label, field, higher, _help in DRIVER_INDICATORS:
        raw_by_ind[key] = {d: float(p[field]) for d, p in params_drivers.items() if field in p}
    notes_by_ind = {key: indicator_notes(raw_by_ind[key], higher)
                    for key, _l, _f, higher, _h in DRIVER_INDICATORS}
    real = validation.get("real_vs_sim", {}) if validation else {}
    for d in sorted(params_drivers):
        notes = {k: notes_by_ind[k].get(d) for k, *_ in DRIVER_INDICATORS}
        overall = round(sum(notes.values()) / len(notes), 1)
        team = lineup.get(d, "")
        n_races = career_drivers.get(d, {}).get("n_races")
        driver_cards.append({
            "id": d, "name": names.get(d, d), "team": team,
            "team_color": team_color(team) if team else "#888888",
            "overall": overall, "level": level_label(overall), "notes": notes,
            "n_races": n_races,
            "small_sample": n_races is not None and n_races < SMALL_SAMPLE_RACES,
            "raw": {k: raw_by_ind[k].get(d) for k, *_ in DRIVER_INDICATORS},
            "sim": {
                "points_mean": round(sim.get("driver_points_mean", {}).get(d, 0.0), 1),
                "champion_prob": round(sim.get("champion_prob", {}).get(d, 0.0), 3),
                "real_points": real.get(d, {}).get("reel"),
            },
        })
    driver_cards.sort(key=lambda c: -c["overall"])

    # ----- écuries -----
    car_raw = {}
    for key, _l, field, higher, _h in CAR_INDICATORS:
        if key == "rythme":
            car_raw[key] = {c: float(p["chassis_pace_s"]) + float(p["engine_pace_s"])
                            for c, p in params_cars.items()}
        else:
            car_raw[key] = {c: float(p[field]) for c, p in params_cars.items() if field in p}
    car_notes = {key: indicator_notes(car_raw[key], higher)
                 for key, _l, _f, higher, _h in CAR_INDICATORS}
    constructor_cards = []
    for c in sorted(params_cars):
        notes = {k: car_notes[k].get(c) for k, *_ in CAR_INDICATORS}
        overall = round(sum(notes.values()) / len(notes), 1)
        constructor_cards.append({
            "id": c, "name": names.get(c, c), "team": c,
            "team_color": team_color(c),
            "overall": overall, "level": level_label(overall), "notes": notes,
            "raw": {k: car_raw[k].get(c) for k, *_ in CAR_INDICATORS},
            "sim": {"points_mean": round(sim.get("constructor_points_mean", {}).get(c, 0.0), 1)},
        })
    constructor_cards.sort(key=lambda c: -c["overall"])

    return {
        "indicators": {
            "drivers": [{"key": k, "label": l, "help": h} for k, l, _f, _hb, h in DRIVER_INDICATORS],
            "constructors": [{"key": k, "label": l, "help": h} for k, l, _f, _hb, h in CAR_INDICATORS],
        },
        "method": ("Note sur 20 : 10 = moyenne de la saison, 4 points par écart-type. "
                   "Note globale = moyenne des six indicateurs."),
        "drivers": driver_cards,
        "constructors": constructor_cards,
    }


def load_lineup(season: int, f1db: Path) -> dict[str, str]:
    """Écurie principale de chaque pilote : celle où il a le plus de manches.

    Les pilotes d'essai (testDriver) ne comptent que s'ils n'ont aucune autre
    engagement : f1db les marque ainsi même quand ils ont couru quelques manches.
    """
    path = f1db / "seasons" / str(season) / "entrants.yml"
    # driver -> ctor -> (manches comptées, engagé comme pilote officiel ?)
    seen: dict[str, dict[str, tuple[int, bool]]] = {}
    for e in yload(path.read_text(encoding="utf-8")) or []:
        for block in e.get("constructors") or [e]:
            ctor = block["constructorId"]
            drivers_ = block.get("drivers") or (
                [{"driverId": block["driverId"], "rounds": block.get("rounds")}]
                if block.get("driverId") else [])
            for d in drivers_:
                official = not d.get("testDriver")
                n = max(1, len(rounds_of(d.get("rounds"))))
                n_prev, off_prev = seen.setdefault(d["driverId"], {}).get(ctor, (0, False))
                seen[d["driverId"]][ctor] = (n_prev + n, off_prev or official)
    lineup = {}
    for drv, ctors in seen.items():
        official = {c: v for c, v in ctors.items() if v[1]}
        pool = official or ctors
        lineup[drv] = max(pool.items(), key=lambda kv: kv[1][0])[0]
    return lineup


def load_names(ids: list[str], f1db: Path, sub: str) -> dict[str, str]:
    out = {}
    for i in ids:
        p = f1db / sub / f"{i}.yml"
        if p.exists():
            info = yload(p.read_text(encoding="utf-8")) or {}
            out[i] = info.get("name") or i
        else:
            out[i] = i.replace("-", " ").title()
    return out


def season_inputs(year: int) -> dict | None:
    sdir = ROOT / str(year)
    sim_path = sdir / "season_sim.json"
    pdir = sdir / "params"
    if not (sim_path.exists() and (pdir / "drivers.json").exists() and (pdir / "cars.json").exists()):
        return None
    return {
        "sim": json.loads(sim_path.read_text(encoding="utf-8")),
        "drivers": json.loads((pdir / "drivers.json").read_text(encoding="utf-8")),
        "cars": json.loads((pdir / "cars.json").read_text(encoding="utf-8")),
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seasons", default=None, help="ex. 2020-2025 ou 2025 (défaut : toutes)")
    args = ap.parse_args(argv)

    years = sorted(int(p.name) for p in ROOT.iterdir() if p.is_dir() and p.name.isdigit())
    if args.seasons:
        if "-" in args.seasons:
            a, b = args.seasons.split("-")
            years = [y for y in years if int(a) <= y <= int(b)]
        else:
            years = [int(args.seasons)]

    f1db = f1db_data_dir()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index = []
    for y in years:
        inp = season_inputs(y)
        if inp is None:
            continue
        sim = inp["sim"]["simulation"]
        validation = inp["sim"].get("validation", {})
        lineup = load_lineup(y, f1db)
        names = load_names(list(inp["drivers"]), f1db, "drivers")
        names.update(load_names(list(inp["cars"]), f1db, "constructors"))
        careers_path = ROOT / str(y) / "params" / "careers.json"
        careers = json.loads(careers_path.read_text(encoding="utf-8")) if careers_path.exists() else None
        data = build_cards(inp["drivers"], inp["cars"], sim, validation, lineup, names, careers)
        data["valeur_probable"] = bool(careers and careers.get("applied"))
        data["season"] = y
        (OUT_DIR / f"{y}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        index.append(y)
        print(f"{y}: {len(data['drivers'])} pilotes, {len(data['constructors'])} écuries")
    # courbes de carrière (valeur probable) pour la page : toutes les saisons disponibles
    from .careers import export_web
    infos = {}
    for y in years:
        cp = ROOT / str(y) / "params" / "careers.json"
        if cp.exists():
            infos[y] = json.loads(cp.read_text(encoding="utf-8"))
    export_web(infos, REPO / "docs" / "data" / "careers.json")
    existing = sorted(int(p.stem) for p in OUT_DIR.glob("[0-9]*.json"))
    (OUT_DIR / "index.json").write_text(json.dumps({"seasons": existing}), encoding="utf-8")
    print(f"OK: {len(index)} saisons écrites dans {OUT_DIR}")


if __name__ == "__main__":
    main()
