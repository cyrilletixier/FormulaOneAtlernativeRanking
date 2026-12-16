# Synthese du projet simulation F1 (etat au 6 decembre 2026)

## C'est quoi

Un simulateur de saison F1 tour par tour, en Monte Carlo vectorisee (numpy, ~200 runs/s,
une saison de 2000 runs en ~10 s, backend cupy possible sur GPU). Il rejoue chaque Grand
Prix (et les sprints) avec un modele de temps au tour: rythme pilote + voiture + moteur,
degradation pneus, effet carburant, air sale, DRS, stands, safety cars, pluie, abandons,
depassements probabilistes. Il sert a deux choses: valider le modele contre le championnat
reel, et faire des scenarios what-if (swap de pilotes, deltas de rythme, etc.).

Donnees: temps au tour Jolpica 1982-2026 (inclus ; API ou export RaceData) + resultats officiels f1db
(sous-module local, 1950-2026). La calibration estime tous les parametres sur les donnees
reelles de la saison.

## Resultats de reference, saison 2025 (2000 runs, seed 42)

| metrique | valeur |
|---|---|
| MAE points pilotes | 16.81 a 17.27 selon le jeu de knobs |
| Spearman | 0.940 a 0.949 |
| top 10 championnat | 9/10 |
| MAE constructeurs | 38 a 40 pts |
| proba champion simulee | Piastri 57.6%, Norris 39.4% (reel: Norris 423 pts) |

## Metriques par position (au lieu des points)

| metrique | valeur |
|---|---|
| MAE position en course (par pilote et GP) | 4.33 places |
| MAE position en qualif | 4.28 places |
| MAE position en sprint | 4.66 places |
| MAE de rang au championnat | 1.52 places |
| top 10 d'une course retrouve | 70.2% |
| top 3 exact d'une course | 2.2% des runs |

Le vrai gain trouve: predire la position modale de chaque pilote au lieu de moyenner les
positions sur les runs fait passer la MAE course de 4.33 a 3.33 (-23%). Re-tuner les knobs
globaux sur l'objectif position ne change quasiment rien (4.326 -> 4.336), et la solution
trouvee sans contrainte est degeree (bruit au max, tout le monde au milieu).

## Pipeline multi-saisons

run_all_seasons.py boucle sur les saisons (ex: 1982-2026): par saison, eventuellement
reimport des tours (--racedata depuis l'export RaceData, --fetch depuis l'API Jolpica), prepare,
calibrate, eventuellement tune des 8 knobs globaux depuis des valeurs neutres (--tune),
puis simulation Monte Carlo + validation vs le vrai championnat, avec le bon bareme de
points selon l'epoque. Snapshots dans params/seasons/S/ et results/seasons/S/, agrege
dans results/all_seasons_sim.json. Avant 1982 pas de temps au tour: backtest
multi-saisons uniquement (f1sim.multiseason, resultats f1db seuls, 1950-2026).

## Ce qui marche et ce qui ne marche pas (constat honnete)

- La sim tour par tour 2025 est solide sur le haut du classement (Spearman 0.94, 9/10),
  moins sur le milieu de grille et les top 3 de course.
- Le backtest multi-saisons (predire la saison S avec uniquement les saisons < S) perd
  contre la baseline naive (copier le classement de l'annee precedente): MAE 66.7 vs 53.4,
  Spearman 0.486 vs 0.778. Hors annees de reset reglementaire, la persistance brute des
  classements bat le modele. Sur les annees de reset (2017, 2022, 2026) le modele tient
  mieux (Spearman ~0.87 en 2017) mais reste faible ailleurs. Le moral des pilotes (EMA)
  n'apporte aucune difference mesurable.
- La validation par saison est in-sample (on calibre et on valide sur la meme saison),
  donc les MAE publiees sont optimistes.

## Limites connues

- DRS modele meme avant 2011, ou il n'existait pas.
- Avant 1995, f1db n'a pas les arrets aux stands (tours de stand reperes par leur lenteur) ;
  avant 1982 il n'y a pas de temps au tour, d'ou le backtest resultats seuls.
- Le fetch Jolpica n'est possible que depuis la machine de l'utilisateur (le serveur
  de calcul n'a pas de reseau vers l'API).
- Les 8 knobs globaux tunes automatiquement tendent vers des solutions de bord
  (bruit max, abandons min) qui reduisent la MAE artificiellement; --tune repart des
  valeurs neutres par saison.

## Inventaire des parametres

docs/PARAMETRES_DETAIL.md liste chaque parametre (pilotes, voitures, moteurs, circuits,
globaux) avec explication et min/max: min/max observes sur les entites calibrees 2025,
 bornes de reglage pour les globaux. Genere par src/f1sim/gen_params_doc.py.

## Commandes principales

```
python run_all.py                                  # pipeline 2025 complet
python -m f1sim.season --runs 2000                 # simule 2025 + validation
python -m f1sim.positions --runs 2000              # metriques par position
python -m f1sim.whatif --swap max-verstappen:mclaren --swap lando-norris:red-bull
python run_all_seasons.py --seasons 1982-2026 --runs 2000 --tune --tune-runs 200
python -m f1sim.multiseason --seasons 2016-2026 --runs 400    # backtest 1950-2026
```
