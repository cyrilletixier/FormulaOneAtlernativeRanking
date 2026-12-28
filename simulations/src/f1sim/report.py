"""Genere la documentation des parametres (docs/PARAMETRES.md) et le rapport de
calibration (docs/CALIBRATION.md), plus optionally le resume de validation
de la saison simulee (results/season_sim.json -> docs/VALIDATION.md).

Usage: python -m f1sim.report
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"
PROC = ROOT / "data" / "processed"

DRIVER_DOC = {
    "pace_race_s": "ecart de rythme course pur en secondes/tour (negatif = plus rapide). Somme pilote + voiture + moteur + pneu.",
    "pace_quali_s": "idem, specialise qualif (nalité sur un tour).",
    "consistency_s": "ecart-type des temps residuels course (s). Plus c'est haut, plus le pilote est irregulier.",
    "consistency_quali_s": "ecart-type des temps residuels qualif (s).",
    "tyre_mgmt": "ratio de degradation observee du pilote par rapport a la moyenne (1.0 = moyen, <1 preserve mieux ses pneus).",
    "dnf_rate": "taux d'abandon observe en 2025 (abandons / courses disputees).",
    "start_skill": "z-score des places gagnees au 1er tour (positif = bon departs).",
    "overtake_skill": "z-score des places gagnees entre la grille et l'arrivee (positif = bon depasseur).",
}
CAR_DOC = {
    "chassis_pace_s": "rythme du chassis seul (s/tour, negatif = rapide), apres retrait de la part moteur.",
    "engine_pace_s": "part moteur dans le rythme de la voiture (s/tour).",
    "quali_pace_s": "rythme qualif de la voiture (s/tour, negatif = rapide).",
    "dev_per_round_s": "developpement en cours de saison: pente de rythme course (s/tour par manche, negatif = la voiture progresse). Estimee par regression (constructor x manche centree).",
    "dev2_per_round2_s": "terme quadratique de la courbe de developpement course (s/tour par manche au carre).",
    "quali_dev_per_round_s": "pente de developpement en qualifications (s/tour par manche), appliquee a la grille de chaque manche.",
    "pit_crew_factor": "vitesse des mecaniciens de l'écurie: facteur applique au temps perdu au stand (1.0 = moyenne, <1 = stands plus rapides). Mediane des durees reelles / mediane globale.",
    "strategy_skill": "qualite de strategie de l'écurie (z-score, positif = bon): oppose du regret moyen entre longueur reelle des stints et longueur cible.",
    "dnf_rate_mechanical": "taux d'abandon non-moteur attribue au chassis (accidents, etc.) / course.",
}
ENGINE_DOC = {
    "pace_s": "rythme moteur pur (s/tour, negatif = rapide). Part moteur x 1/ENGINE_SHARE.",
    "dnf_rate": "taux d'abandon moteur observe (panne moteur / course).",
}
CIRCUIT_DOC = {
    "name": "nom officiel du circuit.",
    "type": "STREET ou permanent. Les rues augmentent la difficulte de depassement.",
    "length_km": "longueur d'un tour (km).",
    "laps": "nombre de tours de la course 2025.",
    "base_lap_s": "temps au tour median observe en course 2025 (s). Sert de reference absolue.",
    "quali_base_s": "meilleur temps qualif median observe (s).",
    "deg_per_lap_s": "degradation estimee des pneus (s/tour perdu avec l'usure).",
    "pit_loss_s": "temps perdu aux stands (duree mediane + marge de trafic).",
    "overtake_difficulty": "1 = tres dur de doubler, 0 = facile. Calcule sur le taux reel de changements de position en piste, hors tours d'arret aux stands, +0.25 si circuit urbain, plafonne a overtake_diff_cap.",
    "sc_prob_per_lap": "probabilite d'une neutralisation par tour (estimee sur les SC reelles 2025).",
    "fuel_effect_s": "effet carburant: s/tour gagnes quand le reservoir s'allege (applique en course).",
    "rain_prob": "probabilite de pluie sur le Grand Prix, detectee dans les temps reels 2025 (ratio rythme course / meilleur temps qualif).",
}
GLOBAL_DOC = {
    "fuel_prior_s_per_lap": "idem fuel_effect_s, valeur globale appliquee avant calibration.",
    "engine_share_assumption": "part de la performance voiture attribuee au moteur (convention, moteur non identifiable separement du chassis en 2025).",
    "points_race / points_sprint": "baremes de points 2025.",
    "drs_window_s": "fenetre DRS: le DRS est actif si l'ecart devant est inferieur a cette valeur (s).",
    "drs_gain_s": "gain de rythme d'une voiture en DRS (s/tour).",
    "dirty_air_window_s": "fenetre d'air sale: penalite si un suiveur est dans cette fenetre derriere.",
    "dirty_air_penalty_s": "penalite d'air sale (s/tour).",
    "sc_delta_s": "ralentissement relatif applique a tout le monde pendant une neutralisation (s/tour ajoutes).",
    "sc_gap_compression": "compression des ecarts pendant une SC (0..1).",
    "sc_laps_min / sc_laps_max": "duree aleatoire d'une neutralisation (tours).",
    "overtake_base_prob": "probabilite de base de tentative de depassement reussie par opportunite.",
    "overtake_pace_gain": "poids de l'avantage de rythme dans la probabilite de depassement.",
    "min_stops / max_stops": "nombre de stands bornes (strategie).",
    "stint_base": "longueur de stint de reference par gomme (tours) avant usure critique.",
    "compound_probs": "probabilite de choisir chaque gomme a un arret.",
    "noise_scale / noise_scale_quali": "echelle du bruit aleatoire sur les temps (course / qualif). Ajuste pour coller aux ecarts reels.",
    "dnf_scale": "echelle appliquee aux taux d'abandon individuels (0 = aucun abandon simule).",
    "deg_scale": "echelle appliquee a la degradation de chaque circuit.",
    "season_mean_round": "manche moyenne de la saison, point central des courbes de developpement (dev_per_round_s).",
    "rain_enabled": "1 = la pluie est simulee (sinon desactive).",
    "rain_pace_compression": "sous la pluie, les ecarts de rythme voiture+pilote sont multiplies par cette valeur (la pluie resserre le peloton).",
    "rain_noise_mult": "multiplicateur de bruit aleatoire sous la pluie.",
    "rain_sc_mult": "multiplicateur de probabilite de safety car sous la pluie.",
    "rain_deg_mult": "multiplicateur de degradation des pneus sous la pluie (pneus pluie/inters).",
}


def _table(rows, headers):
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def _doc_section(doc, keys):
    out = []
    for k in keys:
        if k in doc:
            out.append(f"- {k}: {doc[k]}")
    return "\n".join(out)


def main():
    DOCS.mkdir(exist_ok=True)
    drivers = json.loads((PARAMS / "drivers.json").read_text(encoding="utf-8"))
    cars = json.loads((PARAMS / "cars.json").read_text(encoding="utf-8"))
    engines = json.loads((PARAMS / "engines.json").read_text(encoding="utf-8"))
    circuits = json.loads((PARAMS / "circuits.json").read_text(encoding="utf-8"))
    glob = json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))
    fit = json.loads((PARAMS / "calibration_fit.json").read_text(encoding="utf-8"))

    names = {}
    dp = PROC / "drivers_names.csv"
    if dp.exists():
        for r in pd.read_csv(dp).itertuples():
            names[r.driver_id] = f"{r.given_name} {r.family_name}"
    else:
        for d in drivers:
            names[d] = d

    lines = [
        "# Parametres retenus par la simulation",
        "",
        "Chaque entite (pilote, voiture, moteur, circuit) est decrite par un petit nombre de",
        "parametres, tous calibres sur les donnees reelles de la saison 2025 (temps au tour",
        "Jolpica + resultats f1db). Convention: un ecart de rythme negatif = plus rapide.",
        "",
        "## Pilotes (params/drivers.json)",
        "",
        _doc_section(DRIVER_DOC, list(DRIVER_DOC)),
        "",
        _table([[names.get(d, d)] + [drivers[d].get(k, "") for k in
                 ["pace_race_s", "pace_quali_s", "consistency_s", "tyre_mgmt", "dnf_rate",
                  "start_skill", "overtake_skill"]] for d in sorted(drivers)],
               ["pilote", "pace_race_s", "pace_quali_s", "consistency_s", "tyre_mgmt",
                "dnf_rate", "start_skill", "overtake_skill"]),
        "",
        "## Voitures / chassis (params/cars.json)",
        "",
        _doc_section(CAR_DOC, list(CAR_DOC)),
        "",
        _table([[c] + [cars[c].get(k, "") for k in ["chassis_pace_s", "engine_pace_s",
                 "quali_pace_s", "dev_per_round_s", "dev2_per_round2_s", "quali_dev_per_round_s",
                 "dnf_rate_mechanical"]] for c in sorted(cars)],
               ["voiture", "chassis_pace_s", "engine_pace_s", "quali_pace_s", "dev/manche",
                "dev2/manche2", "quali_dev/manche", "dnf_meca"]),
        "",
        "## Moteurs (params/engines.json)",
        "",
        _doc_section(ENGINE_DOC, list(ENGINE_DOC)),
        "",
        _table([[e] + [engines[e].get(k, "") for k in ["pace_s", "dnf_rate"]] for e in sorted(engines)],
               ["moteur", "pace_s", "dnf_rate"]),
        "",
        "## Circuits (params/circuits.json)",
        "",
        _doc_section(CIRCUIT_DOC, list(CIRCUIT_DOC)),
        "",
        _table([[cid] + [circuits[cid].get(k, "") for k in
                 ["name", "type", "base_lap_s", "quali_base_s", "deg_per_lap_s", "pit_loss_s",
                  "overtake_difficulty", "sc_prob_per_lap"]] for cid in sorted(circuits)],
               ["circuit", "nom", "type", "base_lap_s", "quali_base_s", "deg/tour",
                "pit_loss_s", "overtake_diff", "sc_prob/tour"]),
        "",
        "## Parametres globaux (params/global.json)",
        "",
        _doc_section(GLOBAL_DOC, list(GLOBAL_DOC)),
        "",
        _table([[k, glob[k]] for k in glob], ["cle", "valeur"]),
        "",
    ]
    (DOCS / "PARAMETRES.md").write_text("\n".join(lines), encoding="utf-8")

    cal = [
        "# Rapport de calibration",
        "",
        "Regression OLS sur les temps au tour propres de la saison 2025 (hors tour 1, stands,",
        "neutralisations et valeurs aberrantes), avec effet carburant retire a priori",
        f"({fit.get('fuel_prior_s_per_lap')} s/tour):",
        "",
        f"- tours utilises (course): {fit['race_fit']['n']}, RMSE = {fit['race_fit']['rmse_s']} s, R2 = {fit['race_fit']['r2']}",
        f"- qualifs: {fit['quali_fit']['n']} temps, RMSE = {fit['quali_fit']['rmse_s']} s",
        f"- coefficient de degradation de base (tyre_age): {fit.get('deg_coef_s_per_lap')} s/tour de pneu",
        "",
        "La performance observee de chaque pilote est decomposee en voiture (moyenne ponderee",
        "des pilotes de l'ecurie) + ecart pilote. Le moteur, non identifiable separement du",
        f"chassis en 2025 (1 moteur = 1 chassis), recoit une part conventionnelle de "
        f"{glob.get('engine_share_assumption')} x la performance voiture.",
        "",
    ]
    sim = RESULTS / "season_sim.json"
    if sim.exists():
        s = json.loads(sim.read_text(encoding="utf-8"))
        v = s.get("validation", {})
        sim = s.get("simulation", {})
        cal += [
            "## Validation de la saison simulee (vs saison reelle 2025)",
            "",
            f"- runs Monte Carlo: {sim.get('n_runs')} ({sim.get('seconds')} s, backend {sim.get('backend')})",
            f"- MAE points pilotes: {v.get('points_mae')}",
            f"- Spearman (points pilotes): {v.get('spearman')}",
            f"- top 3 identique: {v.get('top3_exact')}, top 10: {v.get('top10_overlap')}",
            f"- MAE points constructeurs: {v.get('ctor_points_mae')}",
            "",
            "Classement pilotes simule (points moyens) vs reel:",
            "",
            _table([[names.get(d, d), rv["reel"], rv["sim"]] for d, rv in
                    v.get("real_vs_sim", {}).items()],
                   ["pilote", "points reels 2025", "points simules (moyenne)"]),
            "",
        ]
    (DOCS / "CALIBRATION.md").write_text("\n".join(cal), encoding="utf-8")
    print(f"docs ecrits dans {DOCS}")


if __name__ == "__main__":
    main()
