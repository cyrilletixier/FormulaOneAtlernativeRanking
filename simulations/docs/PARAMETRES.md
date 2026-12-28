# Parametres retenus par la simulation

Chaque entite (pilote, voiture, moteur, circuit) est decrite par un petit nombre de
parametres, tous calibres sur les donnees reelles de la saison 2025 (temps au tour
Jolpica + resultats f1db). Convention: un ecart de rythme negatif = plus rapide.

## Pilotes (params/drivers.json)

- pace_race_s: ecart de rythme course pur en secondes/tour (negatif = plus rapide). Somme pilote + voiture + moteur + pneu.
- pace_quali_s: idem, specialise qualif (nalité sur un tour).
- consistency_s: ecart-type des temps residuels course (s). Plus c'est haut, plus le pilote est irregulier.
- consistency_quali_s: ecart-type des temps residuels qualif (s).
- tyre_mgmt: ratio de degradation observee du pilote par rapport a la moyenne (1.0 = moyen, <1 preserve mieux ses pneus).
- dnf_rate: taux d'abandon observe en 2025 (abandons / courses disputees).
- start_skill: z-score des places gagnees au 1er tour (positif = bon departs).
- overtake_skill: z-score des places gagnees entre la grille et l'arrivee (positif = bon depasseur).

| pilote | pace_race_s | pace_quali_s | consistency_s | tyre_mgmt | dnf_rate | start_skill | overtake_skill |
|---|---|---|---|---|---|---|---|
| Alexander Albon | 0.0827 | 0.2224 | 0.9715 | 0.5213 | 0.1808 | -0.098 | -0.3377 |
| Carlos Sainz | -0.0951 | -0.2359 | 0.9004 | 0.9146 | 0.2123 | -0.098 | -0.3504 |
| Charles Leclerc | -0.1913 | -0.2273 | 0.8508 | 1.389 | 0.1409 | -0.098 | 0.0155 |
| Esteban Ocon | 0.0272 | 0.0377 | 0.9443 | 0.9156 | 0.0736 | -0.098 | -0.3476 |
| Fernando Alonso | -0.0387 | -0.2543 | 0.8352 | 0.7593 | 0.1996 | -0.098 | -0.3147 |
| Franco Colapinto | 0.0029 | 0.2125 | 0.963 | 1.2746 | 0.0968 | -0.098 | -0.2691 |
| Gabriel Bortoleto | -0.0494 | 0.0906 | 0.9154 | 1.331 | 0.2268 | -1.1248 | 0.1225 |
| George Russell | -0.0976 | -0.2677 | 0.8343 | 0.975 | 0.0379 | -2.1891 | -0.4864 |
| Isack Hadjar | -0.1623 | -0.1349 | 0.8635 | 1.2681 | 0.158 | -0.098 | -0.2348 |
| Jack Doohan | 0.2115 | 0.1376 | 0.9687 | 0.9658 | 0.3282 | 2.1162 | 0.7711 |
| Andrea Kimi Antonelli | 0.1014 | 0.2835 | 0.8231 | 0.9294 | 0.1847 | -0.098 | -0.2333 |
| Lance Stroll | 0.0213 | 0.2715 | 0.8814 | 1.023 | 0.1378 | 2.3175 | 1.6146 |
| Lando Norris | -0.0293 | -0.0373 | 0.8271 | 0.8685 | 0.1373 | -0.836 | -0.8263 |
| Lewis Hamilton | 0.1804 | 0.2256 | 0.8575 | 1.0921 | 0.1381 | -0.098 | -0.3296 |
| Liam Lawson | 0.5055 | 0.3448 | 0.9184 | 0.745 | 0.2176 | -0.098 | -0.2929 |
| Max Verstappen | -0.4888 | -0.4365 | 0.8084 | 0.925 | 0.0695 | -0.098 | -0.3559 |
| Nico Hülkenberg | 0.0598 | -0.0573 | 0.994 | 0.9791 | 0.1786 | 1.699 | 2.7656 |
| Oliver Bearman | -0.0374 | -0.0328 | 0.9205 | 0.892 | 0.1452 | -0.098 | -0.2666 |
| Oscar Piastri | 0.0092 | 0.0221 | 0.8311 | 0.8035 | 0.1065 | -0.6114 | -0.44 |
| Pierre Gasly | -0.0606 | -0.2009 | 0.8092 | 1.2549 | 0.1436 | -0.098 | -0.3463 |
| Yuki Tsunoda | 0.4597 | 0.4433 | 0.9264 | 0.9193 | 0.0697 | -0.098 | -0.3391 |

## Voitures / chassis (params/cars.json)

- chassis_pace_s: rythme du chassis seul (s/tour, negatif = rapide), apres retrait de la part moteur.
- engine_pace_s: part moteur dans le rythme de la voiture (s/tour).
- quali_pace_s: rythme qualif de la voiture (s/tour, negatif = rapide).
- dev_per_round_s: developpement en cours de saison: pente de rythme course (s/tour par manche, negatif = la voiture progresse). Estimee par regression (constructor x manche centree).
- dev2_per_round2_s: terme quadratique de la courbe de developpement course (s/tour par manche au carre).
- quali_dev_per_round_s: pente de developpement en qualifications (s/tour par manche), appliquee a la grille de chaque manche.
- pit_crew_factor: vitesse des mecaniciens de l'écurie: facteur applique au temps perdu au stand (1.0 = moyenne, <1 = stands plus rapides). Mediane des durees reelles / mediane globale.
- strategy_skill: qualite de strategie de l'écurie (z-score, positif = bon): oppose du regret moyen entre longueur reelle des stints et longueur cible.
- dnf_rate_mechanical: taux d'abandon non-moteur attribue au chassis (accidents, etc.) / course.

| voiture | chassis_pace_s | engine_pace_s | quali_pace_s | dev/manche | dev2/manche2 | quali_dev/manche | dnf_meca |
|---|---|---|---|---|---|---|---|
| alpine | 3.6686 | 0.5423 | 4.0682 | 0.01397 | 0.009147 | 0.03438 | 0.1042 |
| aston-martin | 4.1671 | -0.1327 | 3.8522 | -0.0185 | 0.012275 | -0.00225 | 0.1458 |
| ferrari | 3.0145 | -0.0009 | 3.3529 | 0.01028 | 0.014199 | 0.04398 | 0.125 |
| haas | 4.0258 | -0.0009 | 4.0108 | -0.01512 | 0.01153 | 0.00037 | 0.0417 |
| kick-sauber | 3.9253 | -0.0009 | 4.1207 | -0.0267 | 0.013172 | 0.01761 | 0.1458 |
| mclaren | 2.8524 | -0.1327 | 2.7479 | 0.01233 | 0.012745 | 0.00874 | 0.1042 |
| mercedes | 3.4669 | -0.1327 | 3.254 | -0.00424 | 0.011739 | 0.02735 | 0.0833 |
| racing-bulls | 3.8006 | -0.0045 | 3.5273 | -0.00797 | 0.012139 | -0.008 | 0.1458 |
| red-bull | 3.5026 | -0.0045 | 3.3822 | -0.00702 | 0.011312 | 0.0229 | 0.0625 |
| williams | 4.1542 | -0.1327 | 3.7239 | -0.00947 | 0.010571 | 0.03576 | 0.1458 |

## Moteurs (params/engines.json)

- pace_s: rythme moteur pur (s/tour, negatif = rapide). Part moteur x 1/ENGINE_SHARE.
- dnf_rate: taux d'abandon moteur observe (panne moteur / course).

| moteur | pace_s | dnf_rate |
|---|---|---|
| ferrari | -0.0009 | 0.0556 |
| honda-rbpt | -0.0045 | 0.0 |
| mercedes | -0.1327 | 0.0312 |
| renault | 0.5423 | 0.0417 |

## Circuits (params/circuits.json)

- name: nom officiel du circuit.
- type: STREET ou permanent. Les rues augmentent la difficulte de depassement.
- length_km: longueur d'un tour (km).
- laps: nombre de tours de la course 2025.
- base_lap_s: temps au tour median observe en course 2025 (s). Sert de reference absolue.
- quali_base_s: meilleur temps qualif median observe (s).
- deg_per_lap_s: degradation estimee des pneus (s/tour perdu avec l'usure).
- pit_loss_s: temps perdu aux stands (duree mediane + marge de trafic).
- overtake_difficulty: 1 = tres dur de doubler, 0 = facile. Calcule sur le taux reel de changements de position en piste, hors tours d'arret aux stands, +0.25 si circuit urbain, plafonne a overtake_diff_cap.
- sc_prob_per_lap: probabilite d'une neutralisation par tour (estimee sur les SC reelles 2025).
- fuel_effect_s: effet carburant: s/tour gagnes quand le reservoir s'allege (applique en course).
- rain_prob: probabilite de pluie sur le Grand Prix, detectee dans les temps reels 2025 (ratio rythme course / meilleur temps qualif).

| circuit | nom | type | base_lap_s | quali_base_s | deg/tour | pit_loss_s | overtake_diff | sc_prob/tour |
|---|---|---|---|---|---|---|---|---|
| austin | COTA | RACE | 100.105 | 93.16 | 0.0609 | 25.81 | 0.598 | 0.05357 |
| bahrain | Bahrain | RACE | 98.429 | 91.237 | 0.05651 | 26.6 | 0.05 | 0.06 |
| baku | Baku | STREET | 106.044 | 101.788 | 0.0476 | 22.47 | 0.998 | 0.06 |
| catalunya | Catalunya | RACE | 81.07 | 72.463 | 0.1058 | 23.96 | 0.474 | 0.06 |
| hungaroring | Hungaroring | RACE | 82.276 | 75.641 | 0.05133 | 23.34 | 0.613 | 0.01429 |
| imola | Enzo e Dino Ferrari | RACE | 81.66 | 75.51 | 0.06052 | 32.12 | 0.457 | 0.06 |
| interlagos | José Carlos Pace | RACE | 74.764 | 69.985 | 0.09808 | 25.29 | 0.187 | 0.06 |
| jeddah | Jeddah | STREET | 94.397 | 88.106 | 0.03144 | 22.63 | 0.957 | 0.06 |
| las-vegas | Las Vegas | STREET | 96.113 | 112.161 | 0.01652 | 23.44 | 0.979 | 0.06 |
| lusail | Lusail | RACE | 86.165 | 80.348 | 0.01 | 30.74 | 0.812 | 0.06 |
| marina-bay | Marina Bay | STREET | 97.949 | 90.048 | 0.05261 | 25.88 | 0.886 | 0.01613 |
| melbourne | Albert Park | STREET | 91.993 | 75.98 | 0.01 | 18.02 | 1.126 | 0.06 |
| mexico-city | Hermanos Rodríguez | RACE | 82.703 | 76.638 | 0.07605 | 24.5 | 0.61 | 0.04225 |
| miami | Miami | STREET | 92.28 | 86.965 | 0.03182 | 24.17 | 1.119 | 0.06 |
| monaco | Monaco | STREET | 77.264 | 71.245 | 0.03669 | 26.12 | 1.25 | 0.06 |
| montreal | Gilles Villeneuve | STREET | 76.78 | 71.997 | 0.05748 | 25.4 | 0.774 | 0.06 |
| monza | Monza | RACE | 83.569 | 79.439 | 0.0288 | 26.72 | 0.567 | 0.01887 |
| shanghai | Shanghai | RACE | 97.708 | 91.564 | 0.01 | 24.52 | 0.474 | 0.01786 |
| silverstone | Silverstone | RACE | 103.989 | 85.728 | 0.01 | 30.71 | 0.474 | 0.06 |
| spa-francorchamps | Spa-Francorchamps | RACE | 107.431 | 101.43 | 0.01 | 25.48 | 0.644 | 0.06 |
| spielberg | Red Bull Ring | RACE | 70.723 | 65.058 | 0.08427 | 23.48 | 0.66 | 0.04286 |
| suzuka | Suzuka | RACE | 93.196 | 87.767 | 0.01 | 25.32 | 0.719 | 0.01887 |
| yas-marina | Yas Marina | RACE | 89.653 | 83.016 | 0.04409 | 23.6 | 0.243 | 0.01724 |
| zandvoort | Zandvoort | RACE | 76.085 | 69.472 | 0.05858 | 19.81 | 0.713 | 0.06 |

## Parametres globaux (params/global.json)

- fuel_prior_s_per_lap: idem fuel_effect_s, valeur globale appliquee avant calibration.
- engine_share_assumption: part de la performance voiture attribuee au moteur (convention, moteur non identifiable separement du chassis en 2025).
- points_race / points_sprint: baremes de points 2025.
- drs_window_s: fenetre DRS: le DRS est actif si l'ecart devant est inferieur a cette valeur (s).
- drs_gain_s: gain de rythme d'une voiture en DRS (s/tour).
- dirty_air_window_s: fenetre d'air sale: penalite si un suiveur est dans cette fenetre derriere.
- dirty_air_penalty_s: penalite d'air sale (s/tour).
- sc_delta_s: ralentissement relatif applique a tout le monde pendant une neutralisation (s/tour ajoutes).
- sc_gap_compression: compression des ecarts pendant une SC (0..1).
- sc_laps_min / sc_laps_max: duree aleatoire d'une neutralisation (tours).
- overtake_base_prob: probabilite de base de tentative de depassement reussie par opportunite.
- overtake_pace_gain: poids de l'avantage de rythme dans la probabilite de depassement.
- min_stops / max_stops: nombre de stands bornes (strategie).
- stint_base: longueur de stint de reference par gomme (tours) avant usure critique.
- compound_probs: probabilite de choisir chaque gomme a un arret.
- noise_scale / noise_scale_quali: echelle du bruit aleatoire sur les temps (course / qualif). Ajuste pour coller aux ecarts reels.
- dnf_scale: echelle appliquee aux taux d'abandon individuels (0 = aucun abandon simule).
- deg_scale: echelle appliquee a la degradation de chaque circuit.
- season_mean_round: manche moyenne de la saison, point central des courbes de developpement (dev_per_round_s).
- rain_enabled: 1 = la pluie est simulee (sinon desactive).
- rain_pace_compression: sous la pluie, les ecarts de rythme voiture+pilote sont multiplies par cette valeur (la pluie resserre le peloton).
- rain_noise_mult: multiplicateur de bruit aleatoire sous la pluie.
- rain_sc_mult: multiplicateur de probabilite de safety car sous la pluie.
- rain_deg_mult: multiplicateur de degradation des pneus sous la pluie (pneus pluie/inters).

| cle | valeur |
|---|---|
| season | 2025 |
| season_mean_round | 12.824 |
| overtake_diff_cap | 1.3 |
| engine_share_assumption | 0.35 |
| engine_split_mode | data |
| fuel_prior_s_per_lap | 0.06 |
| points_race | [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] |
| points_fastest_lap | 0 |
| points_sprint | [8, 7, 6, 5, 4, 3, 2, 1] |
| drs_window_s | 1.0 |
| drs_gain_s | 0.45 |
| dirty_air_window_s | 1.2 |
| dirty_air_penalty_s | 0.35 |
| sc_delta_s | 2.5 |
| sc_gap_compression | 0.2 |
| sc_laps_min | 2 |
| sc_laps_max | 4 |
| overtake_base_prob | 0.35 |
| overtake_pace_gain | 0.55 |
| min_stops | 1 |
| max_stops | 3 |
| stint_base | {'SOFT': 18, 'MEDIUM': 28, 'HARD': 38} |
| compound_probs | {'SOFT': 0.25, 'MEDIUM': 0.45, 'HARD': 0.3} |
| rain_enabled | 1 |
| rain_pace_compression | 0.55 |
| rain_noise_mult | 1.6 |
| rain_sc_mult | 3.0 |
| rain_deg_mult | 0.6 |
| noise_scale | 0.7999999999999997 |
| noise_scale_quali | 0.6999612298756841 |
| dnf_scale | 0.2 |
| deg_scale | 1.1133648594170809 |
| tuned | {'objective': 35.61, 'n_runs': 300, 'seconds': 107.4} |
