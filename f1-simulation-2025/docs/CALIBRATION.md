# Rapport de calibration

Regression OLS sur les temps au tour propres de la saison 2025 (hors tour 1, stands,
neutralisations et valeurs aberrantes), avec effet carburant retire a priori
(0.06 s/tour):

- tours utilises (course): 22579, RMSE = 0.8298 s, R2 = 0.9931
- qualifs: 474 temps, RMSE = 0.6988 s
- coefficient de degradation de base (tyre_age): 0.02645 s/tour de pneu

La performance observee de chaque pilote est decomposee en voiture (moyenne ponderee
des pilotes de l'ecurie) + ecart pilote. Le moteur, non identifiable separement du
chassis en 2025 (1 moteur = 1 chassis), recoit une part conventionnelle de 0.35 x la performance voiture.

## Validation de la saison simulee (vs saison reelle 2025)

- runs Monte Carlo: 2000 (9.53 s, backend numpy)
- MAE points pilotes: 17.47
- Spearman (points pilotes): 0.9493
- top 3 identique: False, top 10: 9/10
- MAE points constructeurs: 35.37

Classement pilotes simule (points moyens) vs reel:

| pilote | points reels 2025 | points simules (moyenne) |
|---|---|---|
| Lando Norris | 423 | 452.4 |
| Max Verstappen | 421 | 372.5 |
| Oscar Piastri | 410 | 452.2 |
| George Russell | 319 | 226.2 |
| Charles Leclerc | 242 | 244.9 |
| Lewis Hamilton | 156 | 149.2 |
| Andrea Kimi Antonelli | 150 | 135.1 |
| Alexander Albon | 73 | 56.2 |
| Carlos Sainz | 64 | 63.3 |
| Fernando Alonso | 56 | 62.3 |
| Nico Hülkenberg | 51 | 33.2 |
| Isack Hadjar | 51 | 67.9 |
| Oliver Bearman | 41 | 35.5 |
| Liam Lawson | 38 | 24.8 |
| Esteban Ocon | 38 | 29.8 |
| Lance Stroll | 33 | 27.8 |
| Yuki Tsunoda | 33 | 35.6 |
| Pierre Gasly | 22 | 29.2 |
| Gabriel Bortoleto | 19 | 25.3 |
| Franco Colapinto | 0 | 16.1 |
| Jack Doohan | 0 | 6.5 |
