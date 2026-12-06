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

- runs Monte Carlo: 2000 (9.89 s, backend numpy)
- MAE points pilotes: 17.43
- Spearman (points pilotes): 0.9454
- top 3 identique: False, top 10: 9/10
- MAE points constructeurs: 36.65

Classement pilotes simule (points moyens) vs reel:

| pilote | points reels 2025 | points simules (moyenne) |
|---|---|---|
| Lando Norris | 423 | 445.4 |
| Max Verstappen | 421 | 377.3 |
| Oscar Piastri | 410 | 450.2 |
| George Russell | 319 | 225.7 |
| Charles Leclerc | 242 | 242.5 |
| Lewis Hamilton | 156 | 142.6 |
| Andrea Kimi Antonelli | 150 | 133.7 |
| Alexander Albon | 73 | 54.9 |
| Carlos Sainz | 64 | 61.4 |
| Fernando Alonso | 56 | 66.0 |
| Nico Hülkenberg | 51 | 36.4 |
| Isack Hadjar | 51 | 66.0 |
| Oliver Bearman | 41 | 36.6 |
| Liam Lawson | 38 | 25.3 |
| Esteban Ocon | 38 | 30.7 |
| Lance Stroll | 33 | 28.9 |
| Yuki Tsunoda | 33 | 36.5 |
| Pierre Gasly | 22 | 35.5 |
| Gabriel Bortoleto | 19 | 26.0 |
| Franco Colapinto | 0 | 16.1 |
| Jack Doohan | 0 | 7.2 |
