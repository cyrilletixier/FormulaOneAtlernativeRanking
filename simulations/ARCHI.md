# Architecture — simulations F1 (`simulations/`)

Un seul code commun (`src/f1sim/`) rejoue n'importe quelle saison disposant des données.
Chaque saison simulée a son dossier `simulations/<année>/` (sorties uniquement).
Tout est reproductible depuis les données brutes : aucun patch de donnée, les sorties
sont régénérées à chaque exécution.

## Arborescence

```
simulations/
  src/f1sim/            code commun (pipeline, calibration, Monte Carlo, what-if, backtest)
  tests/                tests unitaires (python tests/test_f1sim.py)
  data/raw/jolpica/     temps au tour Jolpica 1982-2026 (commun à toutes les saisons)
  data/processed/       CSV préparés, gitignorés, réécrits par la dernière saison préparée
  params/               paramètres de travail (dernière saison traitée) ; référence = 2025
  docs/                 PARAMETRES.md, CALIBRATION.md, SYNTHESE.md (généré par report.py)
  results/all_seasons_sim.json  validation agrégée (MAE points, Spearman, top 10, MAE constructeurs)
  run_all.py            pipeline complet (défaut 2025)
  run_all_seasons.py    boucle sur une plage de saisons, écrit simulations/<année>/
  <année>/              sorties de la saison : season_sim.json, params/ (snapshot)
                        (2025 contient aussi whatif.json, positions_compare.json)
```

## Flux de données (par saison S)

```
f1db (data/f1db, sous-module du dépôt)   Jolpica / RaceData (data/raw/jolpica)
        └──────────── prepare_data.py ───────────┘  -> data/processed/*.csv
                            │
                      calibrate.py                 -> params/*.json
                            │
                 season.py (Monte Carlo)           -> <S>/season_sim.json
                            │
          snapshot <S>/params/  +  results/all_seasons_sim.json
```

## Contraintes

- Une saison n'est simulable que si `data/raw/jolpica/laps/S/` contient les tours et que f1db couvre S.
- `params/` et `data/processed/` sont réécrits à chaque saison : pour revenir à la référence 2025, relancer `python run_all.py`.
- Les tests lisent `data/processed/` : `tests/test_f1sim.py` reconstruit d'abord les données 2025.
