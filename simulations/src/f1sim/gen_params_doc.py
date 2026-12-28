"""Genere docs/PARAMETRES_DETAIL.md: pour chaque element (pilote, voiture, moteur,
circuit, global), la liste de ses parametres avec explication, et min/max.

- entites (drivers/cars/engines/circuits): min et max OBSERVES sur les params calibres 2025.
- global: valeur actuelle + bornes de reglage (tuning bounds pour les knobs, bornes
  logiques sinon).

Usage: python -m f1sim.gen_params_doc
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"
OUT = ROOT / "docs" / "PARAMETRES_DETAIL.md"

# (parametre, explication) par fichier d'entites
DESC = {
    "drivers": {
        "pace_race_s": "ecart de rythme course pur (s/tour, negatif = plus rapide)",
        "pace_quali_s": "ecart de rythme qualif (s/tour, negatif = plus rapide)",
        "consistency_s": "ecart-type des residus de temps course (s), plus haut = plus irregulier",
        "consistency_quali_s": "ecart-type des residus de temps qualif (s)",
        "tyre_mgmt": "degradation observee / moyenne (1.0 = moyen, <1 preserve les pneus)",
        "dnf_rate": "taux d'abandon observe (abandons / courses disputees)",
        "start_skill": "z-score des places gagnees au 1er tour (positif = bon departs)",
        "overtake_skill": "z-score des places gagnees grille -> arrivee (positif = bon depasseur)",
    },
    "cars": {
        "chassis_pace_s": "rythme du chassis seul (s/tour, negatif = rapide), part moteur retiree",
        "engine_pace_s": "part moteur dans le rythme de la voiture (s/tour)",
        "quali_pace_s": "rythme qualif de la voiture (s/tour, negatif = rapide)",
        "dev_per_round_s": "pente de developpement course (s/tour par manche, negatif = progresse)",
        "dev2_per_round2_s": "terme quadratique de la courbe de developpement (s/tour/manche^2)",
        "quali_dev_per_round_s": "pente de developpement qualif (s/tour par manche)",
        "dnf_rate_mechanical": "taux d'abandon attribue au chassis (accidents, etc.) / course",
        "pit_crew_factor": "facteur sur le temps perdu au stand (1.0 = moyen, <1 = stands rapides)",
        "strategy_skill": "qualite de strategie de l'écurie (z-score, positif = bon)",
    },
    "engines": {
        "pace_s": "rythme moteur pur (s/tour, negatif = rapide)",
        "dnf_rate": "taux d'abandon moteur observe (panne moteur / course)",
    },
    "circuits": {
        "length_km": "longueur d'un tour (km)",
        "laps": "nombre de tours de la course 2025",
        "base_lap_s": "temps au tour median reel en course (s), reference absolue",
        "quali_base_s": "meilleur temps qualif median reel (s)",
        "deg_per_lap_s": "degradation estimee des pneus (s/tour perdu avec l'usure)",
        "pit_loss_s": "temps perdu aux stands (duree mediane + marge de trafic, s)",
        "overtake_difficulty": "difficulte de depassement (0 = facile, ~1.3 = tres dur)",
        "sc_prob_per_lap": "probabilite d'une neutralisation par tour",
        "fuel_effect_s": "s/tour gagnes quand le reservoir s'allege",
        "rain_prob": "probabilite de pluie sur le GP (detectee dans les temps reels)",
    },
}

# global: cle -> (explication, min, max, est_un_knob_tunable)
GLOBAL = {
    "season": ("saison simulee", 1950, 2026, False),
    "season_mean_round": ("manche centrale des courbes de developpement (dev_per_round_s)", 1.0, 24.0, False),
    "overtake_diff_cap": ("plafond de overtake_difficulty des circuits", 0.5, 2.0, False),
    "engine_share_assumption": ("part de la perf voiture attribuee au moteur (convention)", 0.0, 1.0, False),
    "fuel_prior_s_per_lap": ("effet carburant global (s/tour) applique avant calibration", 0.0, 0.2, False),
    "points_race": ("bareme de points de la course", None, None, False),
    "points_fastest_lap": ("point du meilleur tour (0 = desactive)", 0, 1, False),
    "points_sprint": ("bareme de points du sprint", None, None, False),
    "drs_window_s": ("fenetre DRS: actif si ecart devant < cette valeur (s)", 0.5, 2.0, False),
    "drs_gain_s": ("gain de rythme en DRS (s/tour)", 0.20, 0.80, True),
    "dirty_air_window_s": ("fenetre d'air sale derriere le precedent (s)", 0.5, 2.5, False),
    "dirty_air_penalty_s": ("penalite d'air sale (s/tour)", 0.10, 0.70, True),
    "sc_delta_s": ("ralentissement ajoute a tous pendant une SC (s/tour)", 0.0, 5.0, False),
    "sc_gap_compression": ("compression des ecarts pendant une SC (0..1)", 0.0, 1.0, False),
    "sc_laps_min": ("duree min d'une neutralisation (tours)", 1, 6, False),
    "sc_laps_max": ("duree max d'une neutralisation (tours)", 1, 8, False),
    "overtake_base_prob": ("probabilite de base de depassement reussi par opportunite", 0.10, 0.60, True),
    "overtake_pace_gain": ("poids de l'avantage de rythme dans la probabilite de depassement", 0.20, 1.20, True),
    "min_stops": ("nombre de stands minimum", 1, 3, False),
    "max_stops": ("nombre de stands maximum (strategie)", 1, 4, False),
    "stint_base": ("longueur de stint de reference par gomme (tours)", None, None, False),
    "compound_probs": ("probabilite de choisir chaque gomme a un arret", None, None, False),
    "rain_enabled": ("1 = pluie simulee, 0 = desactive", 0, 1, False),
    "rain_pace_compression": ("sous la pluie, ecarts de rythme x cette valeur (resserre le peloton)", 0.2, 1.0, False),
    "rain_noise_mult": ("multiplicateur de bruit sous la pluie", 1.0, 3.0, False),
    "rain_sc_mult": ("multiplicateur de probabilite de SC sous la pluie", 1.0, 5.0, False),
    "rain_deg_mult": ("multiplicateur de degradation des pneus sous la pluie", 0.2, 1.0, False),
    "noise_scale": ("echelle du bruit aleatoire sur les temps course", 0.15, 0.80, True),
    "noise_scale_quali": ("echelle du bruit aleatoire sur les temps qualif", 0.20, 0.90, True),
    "dnf_scale": ("echelle appliquee aux taux d'abandon individuels (0 = aucun abandon)", 0.20, 1.00, True),
    "deg_scale": ("echelle appliquee a la degradation de chaque circuit", 0.50, 2.00, True),
}

TITLES = {"drivers": "Pilotes (params/drivers.json)", "cars": "Voitures (params/cars.json)",
          "engines": "Moteurs (params/engines.json)", "circuits": "Circuits (params/circuits.json)"}


def fmt(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def main():
    lines = ["# Parametres detailles de la simulation (saison 2025 calibree)",
             "",
             "Pour chaque element, la liste de ses parametres, une explication, et le min / max.",
             "Pour les entites (pilotes, voitures, moteurs, circuits), min et max sont les valeurs",
             "OBSERVE sur les 21 pilotes / 10 voitures / 4 moteurs / 24 circuits calibres en 2025.",
             "Pour les parametres globaux, on donne la valeur actuelle et la plage de reglage",
             "(les knobs marques d'un * sont ceux que tune.py / tune_positions.py explorent par",
             "Nelder-Mead avec exactement ces bornes).",
             "Convention: un ecart de rythme negatif = plus rapide.",
             ""]
    for fname in ["drivers", "cars", "engines", "circuits"]:
        d = json.loads((PARAMS / f"{fname}.json").read_text(encoding="utf-8"))
        descs = DESC[fname]
        keys = [k for k in descs if any(k in v for v in d.values())]
        lines += [f"## {TITLES[fname]}", ""]
        lines += ["| parametre | explication | min observe 2025 | max observe 2025 |", "|---|---|---|---|"]
        for k in keys:
            vals = [v[k] for v in d.values() if k in v and isinstance(v[k], (int, float))]
            lines.append(f"| {k} | {descs[k]} | {fmt(min(vals))} | {fmt(max(vals))} |")
        lines.append("")

    g = json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))
    lines += ["## Parametres globaux (params/global.json)", ""]
    lines += ["| parametre | explication | valeur actuelle | min reglage | max reglage |", "|---|---|---|---|---|"]
    for k, (desc, lo, hi, knob) in GLOBAL.items():
        if k not in g:
            continue
        name = k + (" *" if knob else "")
        v = g[k]
        vs = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else fmt(v) if isinstance(v, float) else str(v)
        lines.append(f"| {name} | {desc} | {vs} | {lo if lo is not None else '-'} | {hi if hi is not None else '-'} |")
    lines.append("")
    lines += ["Les 8 knobs marques * (noise_scale, noise_scale_quali, dnf_scale, overtake_base_prob,",
              "overtake_pace_gain, drs_gain_s, dirty_air_penalty_s, deg_scale) sont les seules variables",
              "que le tuning automatique fait varier; leurs min/max sont les bornes de recherche.",
              ""]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Ecrit dans {OUT} ({len(lines)} lignes)")


if __name__ == "__main__":
    main()
