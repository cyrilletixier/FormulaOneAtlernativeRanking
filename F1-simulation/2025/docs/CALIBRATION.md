# Rapport de calibration

Regression OLS sur les temps au tour propres de la saison 2025 (hors tour 1, stands,
neutralisations et valeurs aberrantes), avec effet carburant retire a priori
(0.06 s/tour):

- tours utilises (course): 22579, RMSE = 0.8241 s, R2 = 0.9932
- qualifs: 474 temps, RMSE = 0.6893 s
- coefficient de degradation de base (tyre_age): 0.02653 s/tour de pneu

La performance observee de chaque pilote est decomposee en voiture (moyenne ponderee
des pilotes de l'ecurie) + ecart pilote. Le moteur, non identifiable separement du
chassis en 2025 (1 moteur = 1 chassis), recoit une part conventionnelle de 0.35 x la performance voiture.

## Validation de la saison simulee (vs saison reelle 2025)

- runs Monte Carlo: 2000 (10.03 s, backend numpy)
- MAE points pilotes: 17.27
- Spearman (points pilotes): 0.9493
- top 3 identique: False, top 10: 9/10
- MAE points constructeurs: 38.09

Classement pilotes simule (points moyens) vs reel:

| pilote | points reels 2025 | points simules (moyenne) |
|---|---|---|
| Lando Norris | 423 | 433.8 |
| Max Verstappen | 421 | 372.9 |
| Oscar Piastri | 410 | 444.1 |
| George Russell | 319 | 226.5 |
| Charles Leclerc | 242 | 234.9 |
| Lewis Hamilton | 156 | 139.6 |
| Andrea Kimi Antonelli | 150 | 135.0 |
| Alexander Albon | 73 | 56.2 |
| Carlos Sainz | 64 | 61.5 |
| Fernando Alonso | 56 | 66.4 |
| Nico Hülkenberg | 51 | 40.4 |
| Isack Hadjar | 51 | 71.2 |
| Oliver Bearman | 41 | 38.5 |
| Liam Lawson | 38 | 27.5 |
| Esteban Ocon | 38 | 32.3 |
| Lance Stroll | 33 | 31.0 |
| Yuki Tsunoda | 33 | 39.2 |
| Pierre Gasly | 22 | 38.2 |
| Gabriel Bortoleto | 19 | 28.3 |
| Franco Colapinto | 0 | 17.3 |
| Jack Doohan | 0 | 8.5 |
