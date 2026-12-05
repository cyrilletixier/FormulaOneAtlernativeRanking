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

- runs Monte Carlo: 2000 (9.66 s, backend numpy)
- MAE points pilotes: 17.18
- Spearman (points pilotes): 0.9551
- top 3 identique: False, top 10: 9/10
- MAE points constructeurs: 35.81

Classement pilotes simule (points moyens) vs reel:

| pilote | points reels 2025 | points simules (moyenne) |
|---|---|---|
| Lando Norris | 423 | 448.1 |
| Max Verstappen | 421 | 376.2 |
| Oscar Piastri | 410 | 450.2 |
| George Russell | 319 | 226.7 |
| Charles Leclerc | 242 | 243.9 |
| Lewis Hamilton | 156 | 145.4 |
| Andrea Kimi Antonelli | 150 | 134.5 |
| Alexander Albon | 73 | 56.4 |
| Carlos Sainz | 64 | 63.2 |
| Fernando Alonso | 56 | 62.9 |
| Nico Hülkenberg | 51 | 36.1 |
| Isack Hadjar | 51 | 67.4 |
| Oliver Bearman | 41 | 35.6 |
| Liam Lawson | 38 | 25.0 |
| Esteban Ocon | 38 | 29.4 |
| Lance Stroll | 33 | 28.1 |
| Yuki Tsunoda | 33 | 35.3 |
| Pierre Gasly | 22 | 31.3 |
| Gabriel Bortoleto | 19 | 26.8 |
| Franco Colapinto | 0 | 16.2 |
| Jack Doohan | 0 | 7.2 |
