# Rapport de calibration

Regression OLS sur les temps au tour propres de la saison 2025 (hors tour 1, stands,
neutralisations et valeurs aberrantes), avec effet carburant retire a priori
(0.06 s/tour):

- tours utilises (course): 22579, RMSE = 0.8258 s, R2 = 0.9932
- qualifs: 474 temps, RMSE = 0.6988 s
- coefficient de degradation de base (tyre_age): 0.02643 s/tour de pneu

La performance observee de chaque pilote est decomposee en voiture (moyenne ponderee
des pilotes de l'ecurie) + ecart pilote. Le moteur, non identifiable separement du
chassis en 2025 (1 moteur = 1 chassis), recoit une part conventionnelle de 0.35 x la performance voiture.

## Validation de la saison simulee (vs saison reelle 2025)

- runs Monte Carlo: 2000 (9.68 s, backend numpy)
- MAE points pilotes: 16.98
- Spearman (points pilotes): 0.9551
- top 3 identique: False, top 10: 9/10
- MAE points constructeurs: 35.68

Classement pilotes simule (points moyens) vs reel:

| pilote | points reels 2025 | points simules (moyenne) |
|---|---|---|
| Lando Norris | 423 | 448.1 |
| Max Verstappen | 421 | 376.7 |
| Oscar Piastri | 410 | 449.7 |
| George Russell | 319 | 227.4 |
| Charles Leclerc | 242 | 243.7 |
| Lewis Hamilton | 156 | 145.6 |
| Andrea Kimi Antonelli | 150 | 134.3 |
| Alexander Albon | 73 | 56.4 |
| Carlos Sainz | 64 | 63.2 |
| Fernando Alonso | 56 | 62.9 |
| Nico Hülkenberg | 51 | 36.6 |
| Isack Hadjar | 51 | 67.2 |
| Oliver Bearman | 41 | 35.7 |
| Liam Lawson | 38 | 25.0 |
| Esteban Ocon | 38 | 29.7 |
| Lance Stroll | 33 | 28.1 |
| Yuki Tsunoda | 33 | 35.0 |
| Pierre Gasly | 22 | 31.0 |
| Gabriel Bortoleto | 19 | 26.4 |
| Franco Colapinto | 0 | 16.0 |
| Jack Doohan | 0 | 7.1 |
