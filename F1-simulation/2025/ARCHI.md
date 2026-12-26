# Architecture — simulation F1 multi-saisons (`F1-simulation/2025`)

Le simulateur est écrit pour la saison 2025 mais le pipeline est paramétré par saison
via la variable `F1SIM_SEASON` (défaut `2025`) et le lanceur `run_all_seasons.py`.
Tout est reproductible depuis les données brutes : aucun patch de donnée, les
sorties sont régénérées à chaque exécution.

## Flux de données (par saison S)

```
f1db (data/f1db, sous-module)          Jolpica / RaceData (data/raw/jolpica)
        │                                        │
        └──────────── prepare_data.py ───────────┘   -> data/processed/*.csv (gitignoré)
                            │
                      calibrate.py                  -> params/*.json
                            │
                  season.py (Monte Carlo, simulate.py) -> results/seasons/S/season_sim.json
                            │
          simulations/S/ (season_sim.json + params/)  +  agrégat results/all_seasons_sim.json
```

## Fichiers clés

| Chemin | Rôle |
|---|---|
| `run_all.py` | Pipeline complet pour une saison (défaut 2025) : prepare, calibrate, season, report, tests |
| `run_all_seasons.py` | Boucle sur une liste/plage de saisons (`--seasons 1985,2024-2026`), écrit `simulations/<S>/` et fusionne `results/all_seasons_sim.json` |
| `src/f1sim/fetch_data.py` | Télécharge les temps au tour Jolpica (réseau) |
| `src/f1sim/import_racedata.py` | Alternative hors-réseau : export RaceData (1982-2026) |
| `src/f1sim/prepare_data.py` | f1db + Jolpica -> CSV plats |
| `src/f1sim/calibrate.py` | Régression OLS sur les tours propres -> `params/` |
| `src/f1sim/simulate.py`, `season.py` | Monte Carlo tour par tour et validation vs championnat réel |
| `src/f1sim/whatif.py` | Scénarios (swap pilotes, deltas) |
| `src/f1sim/multiseason.py` | Backtest 1950-2026 sur résultats f1db seuls |
| `params/` | Paramètres de la **dernière saison traitée** à la racine ; référence versionnée = saison 2025 |
| `../../simulations/S/params/` | Snapshot des paramètres de la saison S (créé par `run_all_seasons.py`) |
| `../../simulations/S/season_sim.json` | Sortie de simulation de la saison S |
| `results/all_seasons_sim.json` | Validation agrégée (MAE points, Spearman, top 10, MAE constructeurs) par saison |

## Contraintes

- Une saison n'est simulable que si `data/raw/jolpica/laps/S/` contient les tours et que f1db couvre S.
- Les paramètres à la racine `params/` sont écrasés à chaque saison : relancer `python run_all.py` (2025) pour revenir à la référence.
- Les temps au tour existent de 1982 à 2026 dans `data/raw/jolpica/laps/` ; les pré-1996 ont moins de détails (secteurs, pneus).
