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
| Alexander Albon | 0.101 | 0.2749 | 0.9155 | 0.4278 | 0.1667 | -0.098 | -0.3637 |
| Carlos Sainz | -0.1053 | -0.2749 | 0.8407 | 0.888 | 0.2083 | -0.098 | -0.3637 |
| Charles Leclerc | -0.2339 | -0.2625 | 0.7892 | 1.4708 | 0.125 | -0.098 | 0.0757 |
| Esteban Ocon | 0.0407 | 0.0628 | 0.8882 | 0.8927 | 0.0417 | -0.098 | -0.3637 |
| Fernando Alonso | -0.0476 | -0.3297 | 0.811 | 0.6242 | 0.2083 | -0.098 | -0.3637 |
| Franco Colapinto | 0.088 | 0.3106 | 0.9024 | 1.4121 | 0.0556 | -0.098 | -0.3637 |
| Gabriel Bortoleto | -0.0686 | 0.0787 | 0.8488 | 1.433 | 0.2083 | -1.1248 | 0.068 |
| George Russell | -0.108 | -0.3123 | 0.7655 | 0.972 | 0.0 | -2.1891 | -0.5345 |
| Isack Hadjar | -0.2035 | -0.1779 | 0.7746 | 1.3886 | 0.125 | -0.098 | -0.3637 |
| Jack Doohan | 0.0373 | 0.0004 | 0.6788 | 1.1054 | 0.3333 | 2.1162 | 1.1741 |
| Andrea Kimi Antonelli | 0.1177 | 0.3123 | 0.755 | 0.9928 | 0.1667 | -0.098 | -0.3637 |
| Lance Stroll | 0.0455 | 0.344 | 0.8399 | 1.0107 | 0.125 | 2.3175 | 2.0128 |
| Lando Norris | -0.0119 | -0.0316 | 0.7785 | 0.8307 | 0.125 | -0.836 | -0.9431 |
| Lewis Hamilton | 0.2337 | 0.2625 | 0.827 | 0.9955 | 0.125 | -0.098 | -0.3637 |
| Liam Lawson | 0.6377 | 0.3677 | 0.856 | 0.7324 | 0.2083 | -0.098 | -0.3637 |
| Max Verstappen | -0.584 | -0.5245 | 0.7398 | 0.9072 | 0.0417 | -0.098 | -0.3637 |
| Nico Hülkenberg | 0.0675 | -0.0754 | 0.9667 | 0.927 | 0.1667 | 1.699 | 3.3781 |
| Oliver Bearman | -0.0422 | -0.0628 | 0.886 | 0.9384 | 0.125 | -0.098 | -0.3637 |
| Oscar Piastri | 0.0124 | 0.0316 | 0.78 | 0.8069 | 0.0833 | -0.6114 | -0.5035 |
| Pierre Gasly | -0.0792 | -0.233 | 0.7559 | 1.3325 | 0.125 | -0.098 | -0.3637 |
| Yuki Tsunoda | 0.5743 | 0.5644 | 0.8906 | 0.9111 | 0.0417 | -0.098 | -0.3637 |

## Voitures / chassis (params/cars.json)

- chassis_pace_s: rythme du chassis seul (s/tour, negatif = rapide), apres retrait de la part moteur.
- engine_pace_s: part moteur dans le rythme de la voiture (s/tour).
- quali_pace_s: rythme qualif de la voiture (s/tour, negatif = rapide).
- dnf_rate_mechanical: taux d'abandon non-moteur attribue au chassis (accidents, etc.) / course.

| voiture | chassis_pace_s | engine_pace_s | quali_pace_s | dnf_meca |
|---|---|---|---|---|
| alpine | 2.8365 | 1.5273 | 4.0691 | 0.1042 |
| aston-martin | 3.0078 | 1.3324 | 3.8589 | 0.1458 |
| ferrari | 2.0091 | 1.4002 | 3.3568 | 0.125 |
| haas | 2.8903 | 1.4002 | 4.0147 | 0.0417 |
| kick-sauber | 2.9015 | 1.4002 | 4.1401 | 0.1458 |
| mclaren | 1.7047 | 1.3324 | 2.7446 | 0.1042 |
| mercedes | 2.2812 | 1.3324 | 3.2663 | 0.0833 |
| racing-bulls | 2.764 | 1.3758 | 3.5821 | 0.1458 |
| red-bull | 2.3463 | 1.3758 | 3.3686 | 0.0625 |
| williams | 2.9043 | 1.3324 | 3.7218 | 0.1458 |

## Moteurs (params/engines.json)

- pace_s: rythme moteur pur (s/tour, negatif = rapide). Part moteur x 1/ENGINE_SHARE.
- dnf_rate: taux d'abandon moteur observe (panne moteur / course).

| moteur | pace_s | dnf_rate |
|---|---|---|
| ferrari | 4.0005 | 0.0556 |
| honda-rbpt | 3.9309 | 0.0 |
| mercedes | 3.8069 | 0.0312 |
| renault | 4.3638 | 0.0417 |

## Circuits (params/circuits.json)

- name: nom officiel du circuit.
- type: STREET ou permanent. Les rues augmentent la difficulte de depassement.
- length_km: longueur d'un tour (km).
- laps: nombre de tours de la course 2025.
- base_lap_s: temps au tour median observe en course 2025 (s). Sert de reference absolue.
- quali_base_s: meilleur temps qualif median observe (s).
- deg_per_lap_s: degradation estimee des pneus (s/tour perdu avec l'usure).
- pit_loss_s: temps perdu aux stands (duree mediane + marge de trafic).
- overtake_difficulty: 1 = tres dur de doubler, 0 = facile. Calcule sur le taux reel de changements de position.
- sc_prob_per_lap: probabilite d'une neutralisation par tour (estimee sur les SC reelles 2025).
- fuel_effect_s: effet carburant: s/tour gagnes quand le reservoir s'allege (applique en course).

| circuit | nom | type | base_lap_s | quali_base_s | deg/tour | pit_loss_s | overtake_diff | sc_prob/tour |
|---|---|---|---|---|---|---|---|---|
| austin | Americas | RACE | 100.105 | 93.16 | 0.0609 | 25.81 | 0.663 | 0.05357 |
| bahrain | Bahrain | RACE | 98.429 | 91.237 | 0.05651 | 26.6 | 0.05 | 0.06 |
| baku | Baku | STREET | 106.044 | 101.788 | 0.0476 | 22.47 | 1.0 | 0.06 |
| catalunya | Catalunya | RACE | 81.07 | 72.463 | 0.1058 | 23.96 | 0.478 | 0.06 |
| hungaroring | Hungaroring | RACE | 82.276 | 75.641 | 0.05133 | 23.34 | 0.638 | 0.01429 |
| imola | Enzo e Dino Ferrari | RACE | 81.66 | 75.51 | 0.06052 | 32.12 | 0.531 | 0.06 |
| interlagos | José Carlos Pace | RACE | 74.764 | 69.985 | 0.09808 | 25.29 | 0.236 | 0.06 |
| jeddah | Jeddah | STREET | 94.397 | 88.106 | 0.03144 | 22.63 | 1.0 | 0.06 |
| las-vegas | Las Vegas | STREET | 96.113 | 112.161 | 0.01652 | 23.44 | 0.991 | 0.06 |
| lusail | Lusail | RACE | 86.165 | 80.348 | 0.01 | 30.74 | 0.751 | 0.06 |
| marina-bay | Marina Bay | STREET | 97.949 | 90.048 | 0.05261 | 25.88 | 0.896 | 0.01613 |
| melbourne | Melbourne | STREET | 91.993 | 75.98 | 0.01 | 18.02 | 1.0 | 0.06 |
| mexico-city | Hermanos Rodríguez | RACE | 82.703 | 76.638 | 0.07605 | 24.5 | 0.684 | 0.04225 |
| miami | Miami | STREET | 92.28 | 86.965 | 0.03182 | 24.17 | 1.0 | 0.06 |
| monaco | Monaco | STREET | 77.264 | 71.245 | 0.03669 | 26.12 | 1.0 | 0.06 |
| montreal | Gilles Villeneuve | STREET | 76.78 | 71.997 | 0.05748 | 25.4 | 0.804 | 0.06 |
| monza | Monza | RACE | 83.569 | 79.439 | 0.0288 | 26.72 | 0.594 | 0.01887 |
| shanghai | Shanghai | RACE | 97.708 | 91.564 | 0.01 | 24.52 | 0.503 | 0.01786 |
| silverstone | Silverstone | RACE | 103.989 | 85.728 | 0.01 | 30.71 | 0.304 | 0.06 |
| spa-francorchamps | Spa-Francorchamps | RACE | 107.431 | 101.43 | 0.01 | 25.48 | 0.613 | 0.06 |
| spielberg | Red Bull Ring | RACE | 70.723 | 65.058 | 0.08427 | 23.48 | 0.664 | 0.04286 |
| suzuka | Suzuka | RACE | 93.196 | 87.767 | 0.01 | 25.32 | 0.69 | 0.01887 |
| yas-marina | Yas Marina | RACE | 89.653 | 83.016 | 0.04409 | 23.6 | 0.279 | 0.01724 |
| zandvoort | Zandvoort | RACE | 76.085 | 69.472 | 0.05858 | 19.81 | 0.742 | 0.06 |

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

| cle | valeur |
|---|---|
| season | 2025 |
| engine_share_assumption | 0.35 |
| fuel_prior_s_per_lap | 0.06 |
| points_race | [25, 18, 15, 12, 10, 8, 6, 4, 2, 1] |
| points_fastest_lap | 1 |
| points_sprint | [8, 7, 6, 5, 4, 3, 2, 1] |
| drs_window_s | 1.0 |
| drs_gain_s | 0.64 |
| dirty_air_window_s | 1.2 |
| dirty_air_penalty_s | 0.298 |
| sc_delta_s | 2.5 |
| sc_gap_compression | 0.2 |
| sc_laps_min | 2 |
| sc_laps_max | 4 |
| overtake_base_prob | 0.282 |
| overtake_pace_gain | 0.69 |
| min_stops | 1 |
| max_stops | 3 |
| stint_base | {'SOFT': 18, 'MEDIUM': 28, 'HARD': 38} |
| compound_probs | {'SOFT': 0.25, 'MEDIUM': 0.45, 'HARD': 0.3} |
| noise_scale | 0.8 |
| noise_scale_quali | 0.574 |
| dnf_scale | 0.2 |
| deg_scale | 1.117 |
