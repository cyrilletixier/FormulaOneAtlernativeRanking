"""Courbes de carrière des pilotes et valeur probable (a priori empirique-bayésien).

Idée : la performance observée d'un pilote sur une saison mélange son talent et du bruit
(peu de courses = bruit fort). On estime, sur les saisons PRÉCÉDENTES uniquement, comment
chaque caractéristique évolue avec l'âge et l'expérience (nombre de GP courus avant la
saison). Cette courbe donne une valeur attendue (prior) et un écart-type (tau), et la
valeur retenue pour le pilote est un compromis prior / observé pondéré par le nombre de
courses (empirical Bayes) :

    prior_d    = courbe(age_d, GP_avant_d)               (features : age-27, (age-27)^2, log(1+GP))
    w_d        = tau^2 / (tau^2 + s^2 / n_d)              (s = bruit par saison, estimé par moments)
    valeur_d   = prior_d + w_d * (observé_d - prior_d)

Les écarts entre valeur observée et valeur retenue sont reportés sur la voiture de l'écurie
(moyenne pondérée par les courses), pour que la somme pilote + voiture de chaque écurie
reste celle observée : c'est la part « constructeur » mise en lumière.

Garanties :
  - aucune donnée future : la courbe d'une saison S n'utilise que les saisons < S ;
  - les sorties observées sont écrites à part (params/drivers_observed.json) ;
  - sans historique suffisant (MIN_ROWS), rien n'est modifié.

Sorties : params/careers.json (courbes, écarts-types, détail par pilote), relu par cards.py.
Désactivable avec F1SIM_CAREER_PRIOR=0.
"""
from __future__ import annotations

import json
import os
from functools import cache
from pathlib import Path

import numpy as np

from .miniyaml import load as yload

ROOT = Path(__file__).resolve().parents[2]
MIN_ROWS = 30            # lignes pilote-saison minimum pour ajuster une courbe
N_CAP = 20               # poids max d'une saison (courses) dans l'ajustement
MIN_RACES_TRAIN = 10     # on n'ajuste la courbe que sur les pilotes ayant couru >= 10 manches
FIRST_TRAIN_SEASON = 1996  # temps au tour fiables (avant : paramètres RaceData incomplets, zéros par défaut)
REF_AGE = 27.0
FIELDS = ("pace_race_s", "pace_quali_s", "consistency_s", "tyre_mgmt", "overtake_skill", "dnf_rate")
# champs pilote dont l'écart est reporté sur la voiture (même unité, relatifs à la voiture)
CAR_FIELD = {"pace_race_s": "chassis_pace_s", "pace_quali_s": "quali_pace_s"}


def enabled() -> bool:
    return os.environ.get("F1SIM_CAREER_PRIOR", "1") != "0"


# ---------------------------------------------------------------- f1db : historique

@cache
def race_history(f1db: str) -> dict[int, dict[str, int]]:
    """Nombre de départs par pilote et par saison (toutes saisons f1db)."""
    base = Path(f1db) / "seasons"
    out: dict[int, dict[str, int]] = {}
    for sdir in base.iterdir():
        if not sdir.name.isdigit():
            continue
        year = int(sdir.name)
        counts: dict[str, int] = {}
        for rdir in (sdir / "races").glob("*"):
            f = rdir / "race-results.yml"
            if not f.exists():
                continue
            for r in yload(f.read_text(encoding="utf-8")) or []:
                d = r.get("driverId")
                if d:
                    counts[d] = counts.get(d, 0) + 1
        out[year] = counts
    return out


@cache
def birth_year(f1db: str, driver: str) -> float | None:
    p = Path(f1db) / "drivers" / f"{driver}.yml"
    if not p.exists():
        return None
    dob = (yload(p.read_text(encoding="utf-8")) or {}).get("dateOfBirth")
    if not dob:
        return None
    y, m, d = (int(x) for x in str(dob).split("-"))
    return y + (m - 1) / 12 + (d - 1) / 365


def age_at(f1db: str, driver: str, season: int) -> float:
    by = birth_year(f1db, driver)
    return REF_AGE if by is None else season + 0.5 - by


def gp_before(hist: dict[int, dict[str, int]], driver: str, season: int) -> int:
    return sum(c.get(driver, 0) for y, c in hist.items() if y < season)


# ---------------------------------------------------------------- courbes

def _features(age: np.ndarray, gp: np.ndarray) -> np.ndarray:
    a = age - REF_AGE
    return np.column_stack([np.ones_like(a), a, a ** 2, np.log1p(gp)])


FEATURE_NAMES = ["constante", "age-27", "(age-27)^2", "log(1+GP avant saison)"]


def _variance_split(drivers: list[str], seasons: list[int], e: np.ndarray, n: np.ndarray) -> tuple[float, float]:
    """Sépare la variance résiduelle en talent persistant (tau^2) et bruit (s^2 / n).

    tau^2 : covariance des résidus d'un même pilote sur deux saisons consécutives (un talent
    persiste, le bruit d'une saison non) — estimateur test-retest, stable même si n varie peu.
    s^2   : variance restante, E[e^2] = tau^2 + s^2 / n, moyennée sur les lignes.
    """
    last: dict[str, tuple[int, float]] = {}
    prods = []
    for d, y, v in sorted(zip(drivers, seasons, e, strict=True), key=lambda t: (t[0], t[1])):
        if d in last and last[d][0] == y - 1:
            prods.append(last[d][1] * v)
        last[d] = (y, v)
    if prods:
        tau2 = float(np.mean(prods))
    else:
        tau2 = float(np.var(e)) * 0.5
    tau2 = max(tau2, 1e-10)
    s2 = max(float(np.mean((e ** 2 - tau2) * n)), 0.0)
    return tau2, s2


def fit_curves(rows: list[dict]) -> dict:
    """rows : {driver, age, gp_before, n, <FIELDS>} pour les saisons passées.

    Pour chaque champ : moindres carrés pondérés (poids = min(n, N_CAP)), puis écart-type
    du prior tau et bruit par saison s estimés par moments : résidu^2 ~ tau^2 + s^2 / n.
    """
    age = np.array([r["age"] for r in rows], float)
    gp = np.array([r["gp_before"] for r in rows], float)
    n = np.array([r["n"] for r in rows], float)
    X = _features(age, gp)
    w = np.minimum(n, N_CAP)
    out = {}
    for f in FIELDS:
        pairs = [(i, r[f]) for i, r in enumerate(rows) if r.get(f) is not None]
        if len(pairs) < MIN_ROWS:
            continue
        idx = np.array([i for i, _ in pairs])
        y = np.array([v for _, v in pairs], float)
        Xf, wf, nf = X[idx], w[idx], n[idx]
        sw = np.sqrt(wf)
        beta, *_ = np.linalg.lstsq(Xf * sw[:, None], y * sw, rcond=None)
        e = y - Xf @ beta
        tau2, s2 = _variance_split(
            [rows[i]["driver"] for i in idx], [rows[i]["season"] for i in idx], e, nf)
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        out[f] = {
            "coef": dict(zip(FEATURE_NAMES, [round(float(b), 6) for b in beta], strict=True)),
            "tau": round(float(np.sqrt(tau2)), 5),          # écart-type de la courbe (talent)
            "s": round(float(np.sqrt(s2)), 5),              # écart-type du bruit à n courses
            "n_rows": int(len(pairs)),
            "r2": round(1 - float(np.sum(e ** 2)) / ss_tot, 4) if ss_tot > 0 else None,
            "_beta": beta, "_tau2": tau2, "_s2": s2,
        }
    return out


def predict(curve: dict, age: float, gp: float) -> float:
    return float(_features(np.array([age]), np.array([gp]))[0] @ curve["_beta"])


MODE = os.environ.get("F1SIM_CAREER_MODE", "n")   # "n" (w = n/(n+K), retenu) ou "bayes" (tau/s, trop de poids sur le prior)
K_RACES = float(os.environ.get("F1SIM_CAREER_K", "5"))
FIELDS_ON = set(os.environ.get("F1SIM_CAREER_FIELDS", ",".join(FIELDS)).split(","))


def posterior(obs: float, prior: float, n: float, curve: dict) -> tuple[float, float]:
    """Valeur retenue et poids de l'observé (0 = prior seul, 1 = observé seul)."""
    n = max(float(n), 1.0)
    if MODE == "n":
        w = n / (n + K_RACES)
    else:
        w = curve["_tau2"] / (curve["_tau2"] + curve["_s2"] / n)
    return prior + w * (obs - prior), w


# ---------------------------------------------------------------- application à une saison

def _history_rows(sim_root: Path, f1db: str, hist, years_before: int) -> list[dict]:
    rows = []
    for y in sorted(int(p.name) for p in sim_root.iterdir() if p.is_dir() and p.name.isdigit()):
        if y >= years_before or y < FIRST_TRAIN_SEASON:
            continue
        obs = observed_drivers(sim_root, y)
        for d, p in obs.items():
            n = hist.get(y, {}).get(d, 0)
            if n < MIN_RACES_TRAIN:
                continue
            row = {"driver": d, "season": y, "n": n, "age": age_at(f1db, d, y),
                   "gp_before": gp_before(hist, d, y)}
            # un zéro exact sur le rythme qualif ou la régularité = pas de mesure (valeur par défaut)
            row.update({f: p.get(f) for f in FIELDS})
            for f in ("pace_quali_s", "consistency_s"):
                if row.get(f) == 0:
                    row[f] = None
            rows.append(row)
    return rows


def observed_drivers(sim_root: Path, year: int) -> dict:
    pdir = sim_root / str(year) / "params"
    for name in ("drivers_observed.json", "drivers.json"):
        p = pdir / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


def apply_career_prior(season: int, drivers: dict, cars: dict, ctor_of_drv: dict,
                       n_races: dict, f1db: str, sim_root: Path = ROOT) -> dict:
    """Remplace drivers[d][champ] par la valeur retenue et reporte l'écart sur la voiture.

    Modifie drivers et cars en place. Retourne le détail (écrit dans params/careers.json).
    """
    hist = race_history(f1db)
    rows = _history_rows(sim_root, f1db, hist, season)
    info: dict = {"season": season, "applied": False, "train_seasons": sorted({r["season"] for r in rows})}
    curves = fit_curves(rows) if rows else {}
    if not curves:
        info["reason"] = f"historique insuffisant ({len(rows)} lignes pilote-saison)"
        return info

    detail = {}
    for d in drivers:
        n = max(int(n_races.get(d, 0)), 1)
        gp = gp_before(hist, d, season)
        age = age_at(f1db, d, season)
        rec = {"n_races": n, "age": round(age, 2), "gp_before": gp, "fields": {}}
        for f, curve in curves.items():
            if f not in drivers[d] or f not in FIELDS_ON:
                continue
            obs = float(drivers[d][f])
            if obs == 0 and f in ("pace_quali_s", "consistency_s"):
                continue  # pas de mesure : on ne touche pas
            prior = predict(curve, age, gp)
            post, w = posterior(obs, prior, n, curve)
            drivers[d][f] = round(post, 4)
            rec["fields"][f] = {"observe": round(obs, 4), "prior": round(prior, 4),
                                "retenu": round(post, 4), "poids_observe": round(w, 3)}
        detail[d] = rec

    # report de l'écart pilote -> voiture, pondéré par les courses de la saison
    car_adjust = {}
    for f, car_f in CAR_FIELD.items():
        if f not in curves:
            continue
        for c in cars:
            seats = [d for d in drivers if ctor_of_drv.get(d) == c and f in detail.get(d, {}).get("fields", {})]
            if not seats:
                continue
            wts = np.array([detail[d]["n_races"] for d in seats], float)
            delta = np.array([detail[d]["fields"][f]["observe"] - detail[d]["fields"][f]["retenu"] for d in seats])
            shift = float(np.sum(wts * delta) / np.sum(wts))
            cars[c][car_f] = round(float(cars[c][car_f]) + shift, 4)
            car_adjust.setdefault(c, {})[car_f] = round(shift, 4)

    info.update({
        "applied": True,
        "curves": {f: {k: v for k, v in c.items() if not k.startswith("_")} for f, c in curves.items()},
        "features": FEATURE_NAMES,
        "n_train_rows": len(rows),
        "car_adjust": car_adjust,
        "drivers": detail,
    })
    return info


# ---------------------------------------------------------------- export pour la page (docs/)

FIELD_LABELS = {
    "pace_race_s": "Rythme course",
    "pace_quali_s": "Qualifications",
    "consistency_s": "Régularité",
    "tyre_mgmt": "Gestion des pneus",
    "overtake_skill": "Dépassements",
    "dnf_rate": "Fiabilité (abandons)",
}
WEB_AGES = list(range(18, 41))
WEB_GP = [0, 50, 150, 300]


def curve_grid(coef: dict, age: int, gp: float) -> float:
    a = age - REF_AGE
    b = list(coef.values())
    return b[0] + b[1] * a + b[2] * a * a + b[3] * float(np.log1p(gp))


def export_web(seasons_info: dict[int, dict], out: Path) -> None:
    """Écrit docs/data/careers.json : courbes par saison (écart-type, R², grille âge x GP)."""
    out_seasons = {}
    for y, info in sorted(seasons_info.items()):
        if not info.get("applied"):
            continue
        fields = {}
        for f, c in info["curves"].items():
            fields[f] = {
                "label": FIELD_LABELS.get(f, f),
                "tau": c["tau"], "s": c["s"], "r2": c["r2"], "n_rows": c["n_rows"],
                "grille": {str(g): [round(curve_grid(c["coef"], a, g), 4) for a in WEB_AGES] for g in WEB_GP},
            }
        out_seasons[str(y)] = {"fields": fields, "n_train_rows": info["n_train_rows"],
                               "train_seasons": info["train_seasons"]}
    doc = {"ages": WEB_AGES, "gp": WEB_GP,
           "explication": ("Valeur probable = courbe(âge, GP courus avant la saison). tau : écart-type "
                           "du talent autour de la courbe ; s : bruit d'une saison (à n courses, s/racine(n))."),
           "seasons": out_seasons}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
