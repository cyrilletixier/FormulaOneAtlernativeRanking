# Parametres detailles de la simulation (saison 2025 calibree)

Pour chaque element, la liste de ses parametres, une explication, et le min / max.
Pour les entites (pilotes, voitures, moteurs, circuits), min et max sont les valeurs
OBSERVE sur les 21 pilotes / 10 voitures / 4 moteurs / 24 circuits calibres en 2025.
Pour les parametres globaux, on donne la valeur actuelle et la plage de reglage
(les knobs marques d'un * sont ceux que tune.py / tune_positions.py explorent par
Nelder-Mead avec exactement ces bornes).
Convention: un ecart de rythme negatif = plus rapide.

## Pilotes (params/drivers.json)

| parametre | explication | min observe 2025 | max observe 2025 |
|---|---|---|---|
| pace_race_s | ecart de rythme course pur (s/tour, negatif = plus rapide) | -0.577 | 0.6111 |
| pace_quali_s | ecart de rythme qualif (s/tour, negatif = plus rapide) | -0.512 | 0.5462 |
| consistency_s | ecart-type des residus de temps course (s), plus haut = plus irregulier | 0.6692 | 0.951 |
| consistency_quali_s | ecart-type des residus de temps qualif (s) | 0.3129 | 1.093 |
| tyre_mgmt | degradation observee / moyenne (1.0 = moyen, <1 preserve les pneus) | 0.4094 | 1.465 |
| dnf_rate | taux d'abandon observe (abandons / courses disputees) | 0 | 0.3333 |
| start_skill | z-score des places gagnees au 1er tour (positif = bon departs) | -2.189 | 2.317 |
| overtake_skill | z-score des places gagnees grille -> arrivee (positif = bon depasseur) | -0.9431 | 3.378 |

## Voitures (params/cars.json)

| parametre | explication | min observe 2025 | max observe 2025 |
|---|---|---|---|
| chassis_pace_s | rythme du chassis seul (s/tour, negatif = rapide), part moteur retiree | 1.477 | 2.794 |
| engine_pace_s | part moteur dans le rythme de la voiture (s/tour) | 1.232 | 1.469 |
| quali_pace_s | rythme qualif de la voiture (s/tour, negatif = rapide) | 2.74 | 4.136 |
| dev_per_round_s | pente de developpement course (s/tour par manche, negatif = progresse) | -0.0267 | 0.01397 |
| dev2_per_round2_s | terme quadratique de la courbe de developpement (s/tour/manche^2) | 0.009147 | 0.0142 |
| quali_dev_per_round_s | pente de developpement qualif (s/tour par manche) | -0.008 | 0.04398 |
| dnf_rate_mechanical | taux d'abandon attribue au chassis (accidents, etc.) / course | 0.0417 | 0.1458 |
| pit_crew_factor | facteur sur le temps perdu au stand (1.0 = moyen, <1 = stands rapides) | 0.99 | 1.022 |
| strategy_skill | qualite de strategie de l'écurie (z-score, positif = bon) | -1.466 | 1.216 |

## Moteurs (params/engines.json)

| parametre | explication | min observe 2025 | max observe 2025 |
|---|---|---|---|
| pace_s | rythme moteur pur (s/tour, negatif = rapide) | 3.521 | 4.196 |
| dnf_rate | taux d'abandon moteur observe (panne moteur / course) | 0 | 0.0556 |

## Circuits (params/circuits.json)

| parametre | explication | min observe 2025 | max observe 2025 |
|---|---|---|---|
| length_km | longueur d'un tour (km) | 3.337 | 7.004 |
| laps | nombre de tours de la course 2025 | 44 | 78 |
| base_lap_s | temps au tour median reel en course (s), reference absolue | 70.72 | 107.4 |
| quali_base_s | meilleur temps qualif median reel (s) | 65.06 | 112.2 |
| deg_per_lap_s | degradation estimee des pneus (s/tour perdu avec l'usure) | 0.01 | 0.1058 |
| pit_loss_s | temps perdu aux stands (duree mediane + marge de trafic, s) | 18.02 | 32.12 |
| overtake_difficulty | difficulte de depassement (0 = facile, ~1.3 = tres dur) | 0.05 | 1.25 |
| sc_prob_per_lap | probabilite d'une neutralisation par tour | 0.01429 | 0.06 |
| fuel_effect_s | s/tour gagnes quand le reservoir s'allege | 0.06 | 0.06 |
| rain_prob | probabilite de pluie sur le GP (detectee dans les temps reels) | 0.03 | 1 |

## Parametres globaux (params/global.json)

| parametre | explication | valeur actuelle | min reglage | max reglage |
|---|---|---|---|---|
| season | saison simulee | 2025 | 1950 | 2026 |
| season_mean_round | manche centrale des courbes de developpement (dev_per_round_s) | 12.82 | 1.0 | 24.0 |
| overtake_diff_cap | plafond de overtake_difficulty des circuits | 1.3 | 0.5 | 2.0 |
| engine_share_assumption | part de la perf voiture attribuee au moteur (convention) | 0.35 | 0.0 | 1.0 |
| fuel_prior_s_per_lap | effet carburant global (s/tour) applique avant calibration | 0.06 | 0.0 | 0.2 |
| points_race | bareme de points de la course | [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] | - | - |
| points_fastest_lap | point du meilleur tour (0 = desactive) | 1 | 0 | 1 |
| points_sprint | bareme de points du sprint | [8, 7, 6, 5, 4, 3, 2, 1] | - | - |
| drs_window_s | fenetre DRS: actif si ecart devant < cette valeur (s) | 1 | 0.5 | 2.0 |
| drs_gain_s * | gain de rythme en DRS (s/tour) | 0.5758 | 0.2 | 0.8 |
| dirty_air_window_s | fenetre d'air sale derriere le precedent (s) | 1.2 | 0.5 | 2.5 |
| dirty_air_penalty_s * | penalite d'air sale (s/tour) | 0.304 | 0.1 | 0.7 |
| sc_delta_s | ralentissement ajoute a tous pendant une SC (s/tour) | 2.5 | 0.0 | 5.0 |
| sc_gap_compression | compression des ecarts pendant une SC (0..1) | 0.2 | 0.0 | 1.0 |
| sc_laps_min | duree min d'une neutralisation (tours) | 2 | 1 | 6 |
| sc_laps_max | duree max d'une neutralisation (tours) | 4 | 1 | 8 |
| overtake_base_prob * | probabilite de base de depassement reussi par opportunite | 0.3184 | 0.1 | 0.6 |
| overtake_pace_gain * | poids de l'avantage de rythme dans la probabilite de depassement | 0.7148 | 0.2 | 1.2 |
| min_stops | nombre de stands minimum | 1 | 1 | 3 |
| max_stops | nombre de stands maximum (strategie) | 3 | 1 | 4 |
| stint_base | longueur de stint de reference par gomme (tours) | {"SOFT": 18, "MEDIUM": 28, "HARD": 38} | - | - |
| compound_probs | probabilite de choisir chaque gomme a un arret | {"SOFT": 0.25, "MEDIUM": 0.45, "HARD": 0.3} | - | - |
| rain_enabled | 1 = pluie simulee, 0 = desactive | 1 | 0 | 1 |
| rain_pace_compression | sous la pluie, ecarts de rythme x cette valeur (resserre le peloton) | 0.55 | 0.2 | 1.0 |
| rain_noise_mult | multiplicateur de bruit sous la pluie | 1.6 | 1.0 | 3.0 |
| rain_sc_mult | multiplicateur de probabilite de SC sous la pluie | 3 | 1.0 | 5.0 |
| rain_deg_mult | multiplicateur de degradation des pneus sous la pluie | 0.6 | 0.2 | 1.0 |
| noise_scale * | echelle du bruit aleatoire sur les temps course | 0.8 | 0.15 | 0.8 |
| noise_scale_quali * | echelle du bruit aleatoire sur les temps qualif | 0.7 | 0.2 | 0.9 |
| dnf_scale * | echelle appliquee aux taux d'abandon individuels (0 = aucun abandon) | 0.2 | 0.2 | 1.0 |
| deg_scale * | echelle appliquee a la degradation de chaque circuit | 1.113 | 0.5 | 2.0 |

Les 8 knobs marques * (noise_scale, noise_scale_quali, dnf_scale, overtake_base_prob,
overtake_pace_gain, drs_gain_s, dirty_air_penalty_s, deg_scale) sont les seules variables
que le tuning automatique fait varier; leurs min/max sont les bornes de recherche.
