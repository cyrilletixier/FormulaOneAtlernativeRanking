# f1-simulation-2025

Simulateur de saison F1 2025, tour par tour, calibre sur les donnees reelles de la saison.
Il rejoue les 24 Grands Prix (et les 6 sprints) en Monte Carlo vectorisee, et permet des
scenarios what-if (echanger deux pilotes, ralentir un pilote de X s/tour, etc.) en
resimulant chaque tour.

## Installation

```
pip install -r requirements.txt
```

Sur une machine avec GPU NVIDIA, installer en plus `cupy-cuda12x` puis lancer avec
`F1SIM_BACKEND=cupy` (ou `--backend cupy`) pour accelerer la Monte Carlo sur GPU.
Sans cupy, tout tourne sur CPU en numpy (~200 runs/s, une saison de 2000 runs en ~10 s).

## Donnees

- Les resultats officiels (calendrier, qualifs, grilles, courses, sprints, abandons,
  standings) viennent de f1db, lu directement depuis le sous-module f1db: `data/f1db/src/data`
  si le simulateur est dans le depot FormulaOneAtlernativeRanking (sous-dossier
  `f1-simulation-2025/`), `../FormulaOneAtlernativeRanking/data/f1db/src/data` s'il est a
  cote du clone, ou `data/raw/f1db/src/data` en copie locale. On peut aussi definir
  `F1DB_DATA`.
- Les temps au tour de 1982 a 2026 (toutes les courses, ~890 000 tours) sont inclus dans
  `data/raw/jolpica/laps/<saison>/`, au format de l'API Jolpica. La saison 2025 vient
  directement de l'API (`python -m f1sim.fetch_data`) ; les autres viennent de l'export
  TracingInsights RaceData (meme base Jolpica/Ergast, publie sur GitHub), converti par
  `python -m f1sim.import_racedata --seasons 1982-2026`. Avant 1982, aucune source
  publique ne fournit les temps au tour.

## Autres saisons (pipeline complet par saison)

```
python run_all_seasons.py --seasons 2023-2026 --fetch --runs 2000
```

Pour chaque saison S, le lanceur enchaîne: `fetch_data --season S` (si --fetch,
réseau requis, à lancer sur ta machine), `prepare_data`, `calibrate`, puis
`season --runs R` tour par tour, avec `F1SIM_SEASON=S`. Les paramètres calibrés
sont snapshots dans `params/seasons/S/` et la sim dans `results/seasons/S/season_sim.json`;
la validation vs championnat réel est agrégée dans `results/all_seasons_sim.json` et
affichée en tableau (MAE points, Spearman, top 10, MAE constructeurs).

f1db couvre toutes les saisons depuis 1950 (résultats, qualifs, grilles, classements),
mais les temps au tour n'existent que depuis 1982: `python run_all_seasons.py
--seasons 1982-2026 --runs 2000` fait donc la simulation tour par tour de 1982 à 2026
(ajouter `--racedata` pour (re)importer les tours depuis l'export RaceData). Avant 1982
(pas de temps au tour), utiliser le backtest multi-saisons ci-dessous, qui ne lit que
les résultats f1db. Avant 1995, f1db n'a pas les arrêts aux stands : les tours de
stand ne sont alors repérés que par leur lenteur.

Le barème de points est choisi automatiquement selon la saison (10-8-6... jusqu'en
2009, 25-18-... à partir de 2010, point du meilleur tour de 2019 à 2024, sprint
8-7-... depuis 2021), donc la validation de chaque saison est comparée au vrai
championnat avec les bons points.

Pour une seule autre année à la main:

```
export F1SIM_SEASON=2024
python -m f1sim.fetch_data --season 2024
python run_all.py --runs 2000
```

`F1SIM_SEASON` est lu par `fetch_data`, `prepare_data` et `calibrate` (défaut 2025).

## Pipeline

```
python run_all.py                 # prepare + calibre + simule 2000 runs + docs + tests
python run_all.py --runs 20000    # Monte Carlo plus fine
```

Etape par etape:

```
python -m f1sim.prepare_data      # YAML/JSON bruts -> data/processed/*.csv
python -m f1sim.calibrate         # OLS sur les tours propres -> params/*.json
python -m f1sim.season --runs 2000 --seed 42   # rejoue la saison -> results/season_sim.json
python -m f1sim.report            # genere docs/PARAMETRES.md et docs/CALIBRATION.md
python tests/test_f1sim.py        # tests rapides
```

## Scenarios what-if

```
python -m f1sim.whatif --swap max-verstappen:mclaren --swap lando-norris:red-bull
python -m f1sim.whatif --driver-delta lando-norris:0.150      # Norris +0.150 s/tour
python -m f1sim.whatif --car-delta ferrari:0.100              # chassis Ferrari +0.100 s/tour
python -m f1sim.whatif --engine-delta mercedes:-0.050         # moteur Mercedes plus rapide
python -m f1sim.whatif --runs 5000 --scenario '{"driver_delta": {"oscar-piastri": 0.2}}'
```

En Python:

```python
from f1sim.season import run_season
r = run_season(n_runs=2000, scenario={"swap_drivers": [["max-verstappen", "mclaren"],
                                                       ["lando-norris", "red-bull"]]})
print(r["sim_standings"][:5])
```

## Architecture

```
src/f1sim/
  prepare_data.py   données brutes (f1db YAML + Jolpica JSON) -> CSV plats
  calibrate.py      régression OLS sur les tours propres -> params/{drivers,cars,engines,circuits,global}.json
  simulate.py       moteur Monte Carlo vectorise (N runs en parallèle, tableaux (N, 20 pilotes))
  season.py         boucle sur les 24 manches + validation vs championnat réel
  whatif.py         scénarios (swap pilotes, deltas pilote/voiture/moteur) + CLI
  tune.py           tuning optionnel des boutons globaux (Nelder-Mead, MAE vs 2025)
  report.py         génère la doc des paramètres
  fetch_data.py     (re)télécharge les temps au tour Jolpica
params/             paramètres calibrés, éditables à la main
data/raw/           données brutes (jolpica inclus, f1db lu depuis le repo voisin)
data/processed/     CSV prêts pour la calibration
results/            season_sim.json (classements simulés + validation)
docs/               PARAMETRES.md (chaque paramètre expliqué) + CALIBRATION.md
```

Convention de signe: un écart de rythme négatif = plus rapide. Chaque paramètre est
documenté en détail dans docs/PARAMETRES.md.

## Evolution des voitures en cours de saison

Chaque voiture a des paramètres de développement estimés par régression sur les temps
réels 2025 (interactions écurie x numéro de manche centré sur `season_mean_round`) :
`dev_per_round_s` et `dev2_per_round2_s` pour la course (courbe linéaire + quadratique),
`quali_dev_per_round_s` pour les qualifications. La simulation applique ces courbes à
chaque Grand Prix, donc une voiture qui a beaucoup développé est plus rapide en fin de
saison, comme dans la réalité, sur la grille comme en course.

## Ecuries et pluie

Chaque écurie a deux paramètres d'exécution, calibrés sur les données 2025 :
`pit_crew_factor` (vitesse des stands, facteur sur le temps perdu au stand) et
`strategy_skill` (qualité de stratégie, z-score basé sur l'écart entre la longueur
réelle des stints et la longueur cible). La simulation les applique à chaque arrêt.

La pluie est détectée manche par manche dans les temps réels (`rain_prob` par circuit,
ratio rythme de course / meilleur temps de qualif). Sous la pluie : les écarts de
rythme sont resserrés, le bruit augmente, les safety cars sont plus fréquentes, la
dégradation des pneus diminue, l'air sale compte moins et le DRS est désactivé.
`rain_enabled: 0` dans params/global.json désactive le module.

## Multi-saisons (backtest 1950-2026)

```
python -m f1sim.multiseason --seasons 2016-2026 --runs 400
```

Enchaîne les saisons à partir des seuls résultats f1db (pas besoin des temps au tour),
avec trois mécanismes: (1) performance constructeur portée d'une saison à l'autre avec
reset aux changements de règlement (table 2009/2014/2017/2022/2026 + détection auto par
chute de corrélation), (2) compétence pilote qui évolue saison après saison avec courbe
d'âge (pic 28-30 ans), (3) moral du pilote en EMA des écarts attendu/réalisé, porté
d'une saison à l'autre. Protocole honnête: la saison S est prédite uniquement avec les
saisons < S. La CLI compare le backtest moral on vs off. Résultats dans
`results/multiseason_sim.json`, détails dans docs/MULTI-SAISONS.md.
