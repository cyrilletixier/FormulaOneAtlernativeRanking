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
                        drivers_observed.json = valeurs brutes (avant valeur probable), careers.json = courbes
  docs/                 PARAMETRES.md, CALIBRATION.md, SYNTHESE.md (généré par report.py)
  results/all_seasons_sim.json  validation agrégée (MAE points, Spearman, top 10, MAE constructeurs)
  results/all_seasons_sim_sans_valeur_probable.json  même validation avant l'a priori de carrière (référence)
  run_all.py            pipeline complet (défaut 2025)
  run_all_seasons.py    boucle sur une plage de saisons, écrit simulations/<année>/
  src/f1sim/cards.py    cartes de saison (notes sur 20 par pilote/écurie) -> docs/data/cards/<année>.json
  src/f1sim/careers.py  valeur probable des pilotes : courbes de carrière (âge, GP courus) + écarts-types,
                        écart observé - retenu reporté sur la voiture (appelé par calibrate)
  tests/test_careers.py tests de la valeur probable (python tests/test_careers.py)
  <année>/              sorties de la saison : season_sim.json, params/ (snapshot)
                        (2025 contient aussi whatif.json, positions_compare.json)
```

## Flux de données (par saison S)

```
f1db (data/f1db, sous-module du dépôt)   Jolpica / RaceData (data/raw/jolpica)
        └──────────── prepare_data.py ───────────┘  -> data/processed/*.csv
                            │
                      calibrate.py                 -> params/*.json
                            │   (careers.py) valeur probable pilote, écart reporté sur la voiture
                            │
                 season.py (Monte Carlo)           -> <S>/season_sim.json
                            │
          snapshot <S>/params/  +  results/all_seasons_sim.json
                            │
          cards.py (f1sim.cards)  -> docs/data/cards/<S>.json + index.json
                            │ (+ écurie de chaque pilote : f1db seasons/<S>/entrants.yml)
          docs/cards.html + docs/js/cards.js (page « Cartes de saison »)
```

Valeur probable (careers.py, pour la saison S) : courbe ajustée sur les saisons 1996..S-1
uniquement (jamais S), sur les pilotes ayant couru >= 10 manches. Pour chaque champ pilote
(rythme course/qualif, régularité, pneus, dépassements, fiabilité) :
  prior = courbe(âge - 27, (âge - 27)^2, log(1 + GP courus avant S))
  retenu = prior + w * (observé - prior), w = n / (n + K), n = manches de S, K = 5
  (F1SIM_CAREER_K ; F1SIM_CAREER_MODE=bayes donne le poids tau^2/(tau^2 + s^2/n), qui
  écrase trop l'observé : la persistance du talent intra-écurie est faible).
L'écart (observé - retenu) des rythmes est reporté sur la voiture de l'écurie (moyenne pondérée
par les courses), pour que pilote + voiture restent la valeur observée en moyenne d'écurie.
Désactivable avec F1SIM_CAREER_PRIOR=0 (reproduit la validation de référence).

Cartes : six indicateurs par pilote (rythme course, qualifs, régularité, pneus,
dépassements, fiabilité) et par écurie (rythme, qualifs, développement, fiabilité,
arrêts, stratégie), notés sur 20 par rapport à la saison (10 = moyenne, 4 points par
écart-type, inversé quand « bas = mieux »). Régénérer : `python -m f1sim.cards`
(depuis simulations/, avec PYTHONPATH=src). Un pilote qui a couru moins de 10 manches porte le drapeau « Peu de courses » (champ
small_sample), et ses notes sont déjà tirées vers la valeur probable. Les silhouettes sont générées en SVG :
aucune photo n'est stockée.

## Contraintes

- Une saison n'est simulable que si `data/raw/jolpica/laps/S/` contient les tours et que f1db couvre S.
- `params/` et `data/processed/` sont réécrits à chaque saison : pour revenir à la référence 2025, relancer `python run_all.py`.
- Les tests lisent `data/processed/` : `tests/test_f1sim.py` reconstruit d'abord les données 2025.
