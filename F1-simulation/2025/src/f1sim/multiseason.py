"""Backtest multi-saisons à partir des résultats f1db (toutes saisons, données locales).

Trois mécanismes, pensés pour tourner sur toutes les saisons 1950-2026 sans
temps au tour (f1db fournit résultats, qualifs, grilles, classements):

1. Voiture: la performance d'un constructeur est portée d'une saison à l'autre
   (carry-over amorti vers la moyenne du plateau), avec un reset complet aux
   années de changement de règlement. Reset = table connue (2009, 2014, 2017,
   2022, 2026) + détection data-driven (chute de corrélation de Spearman entre
   les performances constructeurs de deux saisons consécutives).
2. Pilote: compétence latente qui évolue saison après saison (marche amortie
   vers zéro + écart à la voiture), modulée par une courbe d'âge calculée depuis
   la date de naissance f1db (pic vers 28-30 ans, déclin ensuite).
3. Moral: EMA des écarts "position attendue - position réelle" des dernières
   courses, portée d'une saison à l'autre, qui module la performance prédite
   (un pilote qui enchaîne les surperformances reste porté, et inversement).

Protocole de backtest honnête: la saison S est prédite UNIQUEMENT avec l'état
construit sur les saisons < S, puis comparée au classement réel de S. On compare
ensuite le backtest avec moral activé vs désactivé.

Usage: python -m f1sim.multiseason --seasons 2016-2026 --runs 400
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .miniyaml import load as yload
from .prepare_data import f1db_data_dir, rounds_of

ROOT = Path(__file__).resolve().parents[2]

# Années de reset réglementaire connues (changement majeur de règlement technique)
REGULATION_YEARS = {2009, 2014, 2017, 2022, 2026}
# Seuil de détection data-driven: corrélation de Spearman < seuil => reset détecté
REG_DETECT_CORR = 0.35

# Barèmes de points par époque (le dernier wins pour l'année donnée)
POINTS_RACE = [
    (2010, [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]),
    (1991, [10, 8, 6, 5, 4, 3, 2, 1]),
    (1961, [9, 6, 4, 3, 2, 1]),
    (1950, [8, 6, 4, 3, 2, 1]),
]
POINTS_SPRINT = [8, 7, 6, 5, 4, 3, 2, 1]  # depuis 2021


def points_table(year: int, sprint: bool = False) -> list[float]:
    if sprint and year >= 2021:
        return POINTS_SPRINT
    table = POINTS_RACE[0][1]
    for start, t in POINTS_RACE:
        if year >= start:
            table = t
            break
    return table


def age_adjust(age: float) -> float:
    """Ajustement de performance en points/course selon l'âge (pic ~28-30 ans).

    Convention documentée: -0.35 pts/course par année au-delà de 30 ans,
    -0.5 pts/course par année en dessous de 22 ans.
    """
    return -(0.35 * max(0.0, age - 30.0) + 0.5 * max(0.0, 22.0 - age))


def spearman(a, b) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def load_season(data: Path, year: int) -> dict:
    """Charge une saison f1db (résultats uniquement, pas besoin des temps au tour)."""
    sdir = data / "seasons" / str(year)
    if not sdir.exists():
        raise FileNotFoundError(f"saison {year} absente de {data}")
    entrants = {}
    for e in yload((sdir / "entrants.yml").read_text(encoding="utf-8")) or []:
        ctor = e["constructorId"]
        for d in e.get("drivers") or []:
            if d.get("testDriver"):
                continue
            for rnd in sorted(rounds_of(d.get("rounds"))):
                entrants.setdefault(rnd, {})[d["driverId"]] = ctor
    races = []
    races_dir = sdir / "races"
    if races_dir.exists():
        for rd in sorted(races_dir.iterdir()):
            if not rd.is_dir():
                continue
            try:
                rnd = int(rd.name.split("-", 1)[0])  # "01-australia" -> 1
            except ValueError:
                continue
            results = {}
            rf = rd / "race-results.yml"
            if rf.exists():
                for x in yload(rf.read_text(encoding="utf-8")) or []:
                    try:
                        pos = int(x["position"])
                    except (TypeError, ValueError):
                        pos = 10 ** 6  # "DNF", "DNS", etc.
                    results[x["driverId"]] = {
                        "position": pos, "points": float(x.get("points") or 0),
                        "grid": x.get("gridPosition"),
                        "retired": bool(x.get("reasonRetired")) or pos >= 10 ** 6,
                        "ctor": x.get("constructorId"),
                    }
            sprint = None
            sf = rd / "sprint-race-results.yml"
            if sf.exists():
                sprint = {}
                for x in yload(sf.read_text(encoding="utf-8")) or []:
                    try:
                        spos = int(x["position"])
                    except (TypeError, ValueError):
                        spos = 10 ** 6
                    sprint[x["driverId"]] = {
                        "position": spos,
                        "points": float(x.get("points") or 0),
                        "retired": bool(x.get("reasonRetired")) or spos >= 10 ** 6,
                    }
            races.append({"round": rnd, "entrants": entrants.get(rnd, {}),
                          "results": results, "sprint": sprint})
    races.sort(key=lambda x: x["round"])
    ds = yload((sdir / "driver-standings.yml").read_text(encoding="utf-8")) or []
    standings = {x["driverId"]: float(x.get("points") or 0) for x in ds}
    cs = yload((sdir / "constructor-standings.yml").read_text(encoding="utf-8")) or []
    cstandings = {x["constructorId"]: float(x.get("points") or 0) for x in cs}
    return {"year": year, "races": races, "standings": standings, "ctor_standings": cstandings}


def driver_birth_years(data: Path) -> dict[str, int]:
    out = {}
    ddir = data / "drivers"
    if not ddir.exists():
        return out
    for f in ddir.glob("*.yml"):
        try:
            d = yload(f.read_text(encoding="utf-8"))
            dob = d.get("dateOfBirth")
            if dob:
                out[d["id"]] = int(str(dob)[:4])
        except Exception:
            continue
    return out


def detect_regulation_resets(ctor_pace_by_year: dict[int, dict[str, float]]) -> dict[int, str]:
    """Année -> raison du reset ('reglement' table connue, 'detecte' data-driven, ou '-')."""
    years = sorted(ctor_pace_by_year)
    out = {}
    for i, y in enumerate(years):
        if y in REGULATION_YEARS:
            out[y] = "reglement"
            continue
        if i == 0:
            out[y] = "-"
            continue
        prev = ctor_pace_by_year[years[i - 1]]
        cur = ctor_pace_by_year[y]
        common = sorted(set(prev) & set(cur))
        if len(common) >= 4:
            rho = spearman([prev[c] for c in common], [cur[c] for c in common])
            out[y] = "detecte" if rho < REG_DETECT_CORR else "-"
        else:
            out[y] = "-"
    return out


class MultiseasonSim:
    """État porté d'une saison à l'autre: pace constructeur, skill pilote, moral pilote."""

    def __init__(self, morale_gain: float = 0.15, morale_alpha: float = 0.25,
                 carry: float = 0.75, noise: float = 2.5, dnf_rate: float = 0.07,
                 seed: int = 42):
        self.morale_gain = morale_gain
        self.morale_alpha = morale_alpha
        self.carry = carry
        self.noise = noise
        self.dnf_rate = dnf_rate
        self.rng = np.random.default_rng(seed)
        self.ctor_pace: dict[str, float] = {}   # points/course attendus par constructeur
        self.skill: dict[str, float] = {}       # écart du pilote à sa propre voiture (pts/course)
        self.morale: dict[str, float] = {}      # EMA écart de position (positif = surperf)
        self.league_mean = 3.0                  # ~ points/course moyens du plateau

    # ---------- prédiction d'une saison ----------
    def predict(self, seas: dict, birth: dict[str, int],
                reset_years: set[int]):
        """Points/course prédits par pilote pour la saison (avant de la voir)."""
        y = seas["year"]
        reset = y in reset_years
        # agrège les engagements de la saison: constructeur majoritaire par pilote
        votes: dict[str, dict[str, int]] = {}
        for race in seas["races"]:
            for d, c in race["entrants"].items():
                votes.setdefault(d, {})
                votes[d][c] = votes[d].get(c, 0) + 1
        ctor_of = {d: max(v, key=v.get) for d, v in votes.items()}
        pred = {}
        for d, c in ctor_of.items():
            base = self.league_mean if reset else self.ctor_pace.get(c, self.league_mean)
            age = (y + 0.5) - birth.get(d, y - 27)  # âge ~ milieu de saison, défaut 27 ans
            pred[d] = base + self.skill.get(d, 0.0) + age_adjust(age) \
                + self.morale_gain * self.morale.get(d, 0.0)
        return pred, ctor_of

    def simulate_season(self, seas: dict, pred: dict, ctor_of: dict,
                        runs: int = 400) -> dict[str, float]:
        """Monte Carlo sur les courses de la saison; retourne les points moyens par pilote."""
        y = seas["year"]
        drivers = sorted(pred)
        didx = {d: i for i, d in enumerate(drivers)}
        n = len(drivers)
        pts = np.zeros((runs, n))
        table_race = points_table(y)
        table_sprint = points_table(y, sprint=True)
        for race in seas["races"]:
            ent = [d for d in race["entrants"] if d in didx]
            if not ent:
                continue
            idx = np.array([didx[d] for d in ent])
            base = np.array([pred[d] for d in ent])
            m = len(ent)
            for r in range(runs):
                score = base + self.rng.normal(0, self.noise, m)
                dnf = self.rng.random(m) < self.dnf_rate
                score = np.where(dnf, -1e9 + self.rng.random(m), score)
                order = np.argsort(-score)
                for pos, k in enumerate(order, start=1):
                    p = table_race[pos - 1] if pos - 1 < len(table_race) else 0.0
                    pts[r, idx[k]] += p
                if race["sprint"]:
                    score = base + self.rng.normal(0, self.noise * 0.7, m)
                    dnf = self.rng.random(m) < self.dnf_rate
                    score = np.where(dnf, -1e9 + self.rng.random(m), score)
                    order = np.argsort(-score)
                    for pos, k in enumerate(order, start=1):
                        p = table_sprint[pos - 1] if pos - 1 < len(table_sprint) else 0.0
                        pts[r, idx[k]] += p
        return {d: float(pts[:, didx[d]].mean()) for d in drivers}

    # ---------- mise à jour de l'état après avoir observé la saison réelle ----------
    def observe(self, seas: dict, pred: dict, ctor_of: dict, reset_years: set[int]):
        y = seas["year"]
        n_races = max(1, len(seas["races"]))
        # pace constructeur observée (points réels / course)
        ctor_obs = {c: p / n_races for c, p in seas["ctor_standings"].items()}
        if ctor_obs:
            self.league_mean = float(np.mean(list(ctor_obs.values())))
        reset = y in reset_years
        if reset:
            self.ctor_pace = {c: self.league_mean for c in ctor_obs}
        else:
            for c, v in ctor_obs.items():
                prev = self.ctor_pace.get(c, self.league_mean)
                self.ctor_pace[c] = self.carry * prev + (1 - self.carry) * v \
                    if c in self.ctor_pace else v
        # skill pilote: écart observé à sa voiture, shrunk selon le nombre de courses
        counts: dict[str, float] = {}
        pts: dict[str, float] = {}
        for race in seas["races"]:
            for d, r in race["results"].items():
                counts[d] = counts.get(d, 0) + 1
                pts[d] = pts.get(d, 0) + r["points"]
        for d, c in ctor_of.items():
            if d not in counts:
                continue
            n = counts[d]
            obs = pts[d] / n
            expected = pred.get(d, self.ctor_pace.get(c, self.league_mean))
            resid = (obs - expected) * (n / (n + 3.0))  # shrinkage petit échantillon
            self.skill[d] = 0.7 * self.skill.get(d, 0.0) + resid
        # moral: EMA par course des écarts position attendue - position réelle
        for race in seas["races"]:
            res = race["results"]
            ent = [d for d in race["entrants"] if d in pred]
            if not ent:
                continue
            order = sorted(ent, key=lambda d: -pred[d])
            exp_pos = {d: i + 1 for i, d in enumerate(order)}
            for d, r in res.items():
                if d not in exp_pos:
                    continue
                a = min(r["position"], len(ent) + 1) if not r["retired"] else len(ent) + 1
                resid = exp_pos[d] - a  # >0 = surperformance
                m = self.morale.get(d, 0.0)
                self.morale[d] = float(np.clip((1 - self.morale_alpha) * m
                                               + self.morale_alpha * resid, -6.0, 6.0))


def season_metrics(sim_points: dict[str, float], real: dict[str, float]) -> dict:
    common = sorted(set(sim_points) & set(real))
    if len(common) < 3:
        return {"mae": None, "spearman": None, "top10": None, "n": len(common)}
    s = np.array([sim_points[d] for d in common])
    r = np.array([real[d] for d in common])
    top10_sim = set(sorted(common, key=lambda d: -sim_points[d])[:10])
    top10_real = set(sorted(common, key=lambda d: -real[d])[:10])
    return {"mae": float(np.mean(np.abs(s - r))), "spearman": spearman(s, r),
            "top10": len(top10_sim & top10_real), "n": len(common)}


def run_backtest(data: Path, years: list[int], runs: int = 400, seed: int = 42,
                 morale_gain: float = 0.15) -> dict:
    birth = driver_birth_years(data)
    seasons = {y: load_season(data, y) for y in years}
    # détection des resets sur les paces constructeurs observées
    ctor_pace_obs = {}
    for y, s in seasons.items():
        n = max(1, len(s["races"]))
        ctor_pace_obs[y] = {c: p / n for c, p in s["ctor_standings"].items()}
    resets = detect_regulation_resets(ctor_pace_obs)
    reset_years = {y for y, why in resets.items() if why != "-"}
    out = {"years": years, "runs": runs, "seed": seed, "morale_gain": morale_gain,
           "regulation_resets": resets, "seasons": []}
    sim = MultiseasonSim(morale_gain=morale_gain, seed=seed)
    for y in years:
        seas = seasons[y]
        pred, ctor_of = sim.predict(seas, birth, reset_years)
        sim_points = sim.simulate_season(seas, pred, ctor_of, runs=runs)
        m = season_metrics(sim_points, seas["standings"])
        # MAE constructeurs
        ctor_sim: dict[str, float] = {}
        for d, p in sim_points.items():
            c = ctor_of.get(d)
            if c:
                ctor_sim[c] = ctor_sim.get(c, 0) + p
        cm = season_metrics(ctor_sim, seas["ctor_standings"])
        out["seasons"].append({
            "year": y, "reset": resets.get(y, "-"), "mae": m["mae"],
            "spearman": m["spearman"], "top10": m["top10"], "n_drivers": m["n"],
            "ctor_mae": cm["mae"], "sim_points": sim_points,
            "real_points": {d: seas["standings"][d] for d in sim_points if d in seas["standings"]},
        })
        sim.observe(seas, pred, ctor_of, reset_years)
    maes = [s["mae"] for s in out["seasons"] if s["mae"] is not None]
    rhos = [s["spearman"] for s in out["seasons"] if s["spearman"] is not None]
    t10 = [s["top10"] for s in out["seasons"] if s["top10"] is not None]
    out["summary"] = {"mae_mean": float(np.mean(maes)) if maes else None,
                      "spearman_mean": float(np.mean(rhos)) if rhos else None,
                      "top10_mean": float(np.mean(t10)) if t10 else None}
    return out


def parse_years(spec: str) -> list[int]:
    return sorted(rounds_of(spec))


def main():
    ap = argparse.ArgumentParser(description="Backtest multi-saisons f1db")
    ap.add_argument("--seasons", default="2016-2026")
    ap.add_argument("--runs", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--morale", default="both", choices=["on", "off", "both"])
    ap.add_argument("--morale-gain", type=float, default=0.15)
    ap.add_argument("--out", default=str(ROOT / "results" / "multiseason_sim.json"))
    args = ap.parse_args()
    data = f1db_data_dir()
    years = parse_years(args.seasons)
    results = {}
    for mode, gain in (("on", args.morale_gain), ("off", 0.0)):
        if args.morale == "both" or args.morale == mode:
            results[mode] = run_backtest(data, years, runs=args.runs, seed=args.seed,
                                         morale_gain=gain)
    resets = next(iter(results.values()))["regulation_resets"]
    print("Resets règlement détectés: " + (", ".join(
        f"{y} ({w})" for y, w in resets.items() if w != "-") or "aucun"))
    for mode, res in results.items():
        print(f"\n== moral {mode} (gain={res['morale_gain']}) ==")
        print("saison  reset   MAE pts  spearman  top10/10  MAE ctor")
        for s in res["seasons"]:
            print(f"{s['year']}   {s['reset']:<6}  {s['mae']:7.2f}  {s['spearman']:8.3f}  "
                  f"{s['top10']:>2}/10     {s['ctor_mae']:7.2f}")
        sm = res["summary"]
        print(f"MOYENNE  MAE={sm['mae_mean']:.2f}  spearman={sm['spearman_mean']:.3f}  "
              f"top10={sm['top10_mean']:.1f}/10")
    out = {"morale_modes": results}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nrésultats écrits dans {args.out}")


if __name__ == "__main__":
    main()
