# Multi-saisons (backtest sur toutes les saisons f1db)

`python -m f1sim.multiseason --seasons 2016-2026 --runs 400` enchaîne les saisons en
partant uniquement des résultats f1db (résultats de course et de sprint, engagements,
classements), donc sans temps au tour et sur toutes les saisons 1950-2026 quand le
sous-module f1db est complet. La simulation 2025 tour par tour reste dans `season.py`; ici on simule chaque
course par un classement Monte Carlo basé sur le rythme prédit de chaque pilote.

## Protocole de backtest

Honnête: pour prédire la saison S, l'état utilisé ne contient que les saisons < S
(jamais les résultats de S). Après chaque saison simulée, l'état est mis à jour avec
les résultats réels de S, puis on passe à S+1. La comparaison saison par saison contre
les classements réels donne les métriques (MAE points, Spearman, top 10 commun).

## 1. Voiture: carry-over et resets de règlement

La performance d'un constructeur est exprimée en points/course (points du championnat
divisés par le nombre de manches). D'une saison à l'autre:

- si l'année est une année de reset réglementaire, toutes les écuries repartent de la
  moyenne du plateau;
- sinon, la pace prédite est un mélange carry-over / observation: 75% de l'état
  précédent, 25% de l'observation de la saison passée.

Les resets sont déterminés par deux mécanismes:

- une table connue: 2009, 2014, 2017, 2022, 2026 (changements majeurs de règlement);
- une détection data-driven: si la corrélation de Spearman entre les paces des
  constructeurs de deux saisons consécutives tombe sous 0.35, la saison est marquée
  "detecte" et traitée comme un reset.

## 2. Pilote: compétence latente et âge

Chaque pilote a une compétence latente (écart de points/course à sa propre voiture,
shrunkée quand il a peu couru: n/(n+3)). Mise à jour saisonnière: 70% de l'ancienne
valeur + résidu observé, donc marche amortie vers zéro.

Une courbe d'âge est appliquée à la prédiction, calculée depuis la date de naissance
f1db: pic vers 28-30 ans, -0.35 pts/course par an au-delà de 30 ans, -0.5 pts/course
par an en dessous de 22 ans (convention documentée, ajustable dans `age_adjust`).

## 3. Moral

Le moral d'un pilote est une EMA (alpha = 0.25, bornée [-6, +6]) des écarts
"position attendue - position réelle" course par course (un abandon compte comme
dernière position +1). Positif = le pilote surperforme régulièrement. Porté d'une
saison à l'autre, il module la prédiction via `morale_gain` (défaut 0.15 pts/course
par point de moral). Le CLI compare le backtest avec moral on et off (`--morale both`).

## Barèmes de points

Par époque: 1950-1960 8-6-4-3-2-1, 1961-1990 9-6-4-3-2-1, 1991-2009 10-8-6-5-4-3-2-1,
2010+ 25-18-15-12-10-8-6-4-2-1, sprints 2021+ 8-7-...-1 (fonction `points_table`).

## Limites

- Avant 1996 il n'y a pas de temps au tour Jolpica, mais ce module n'en a pas besoin:
  il ne lit que les résultats f1db.
- Le modèle de course est simplifié (classement par score bruité + taux d'abandon
  global 7%), pas un tour-par-tour: il prédit des classements de championnat, pas des
  chronos.
- Le moral est corrélé à la performance passée, donc une partie de son effet est déjà
  dans le carry-over; la comparaison on/off dans `results/multiseason_sim.json` montre
  son apport marginal réel.
