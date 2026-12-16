"""Calcul ELO pilotes course par course, avec variantes réglables.

Par défaut (config actuelle), le comportement est identique à l'historique :
abandons mécaniques exclus, ELO figé pendant les absences, K constant.

Variantes (toutes désactivées par défaut) :
- abandons mécaniques comptés avec un poids réduit (``mechanical_dnf_weight``),
  éventuellement proportionnel à la part de course effectuée ;
- après une absence (``absence_min_days``) : rapprochement de l'ELO vers la
  valeur initiale (``absence_decay_per_year``) puis K renforcé pendant
  quelques courses (``return_k_boost`` sur ``return_k_races`` courses).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .elo_math import EloResultRow, expected_score
from .ranking import RaceEntry, RankedEntry, classify_dnf, outcome, rank_entries


@dataclass(frozen=True)
class DriverEloParams:
    k: float = 50.0
    initial_elo: float = 1000.0
    scale: float = 600.0
    # 0 = abandons mécaniques exclus (comportement historique)
    mechanical_dnf_weight: float = 0.0
    # Pondère en plus par la part de course faite (tours / tours du vainqueur)
    mechanical_dnf_weight_by_laps: bool = False
    # Absence : seuil en jours entre deux courses du pilote (0 = désactivé)
    absence_min_days: int = 0
    # Fraction de l'écart à initial_elo résorbée par année d'absence
    absence_decay_per_year: float = 0.0
    # K multiplié par ce facteur à la 1re course du retour, puis retour
    # linéaire à 1 sur return_k_races courses
    return_k_boost: float = 1.0
    return_k_races: int = 0

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> DriverEloParams:
        weight = config.get("mechanical_dnf_weight")
        if weight is None:
            # Compatibilité : exclude_mechanical_dnf=false => poids plein
            weight = 0.0 if bool(config.get("exclude_mechanical_dnf", True)) else 1.0
        return cls(
            k=float(config.get("k", 50)),
            initial_elo=float(config.get("initial_elo", 1000)),
            scale=float(config.get("scale", 600)),
            mechanical_dnf_weight=float(weight),
            mechanical_dnf_weight_by_laps=bool(config.get("mechanical_dnf_weight_by_laps", False)),
            absence_min_days=int(config.get("absence_min_days", 0)),
            absence_decay_per_year=float(config.get("absence_decay_per_year", 0.0)),
            return_k_boost=float(config.get("return_k_boost", 1.0)),
            return_k_races=int(config.get("return_k_races", 0)),
        )

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class DriverEloState:
    ratings: dict[str, float] = field(default_factory=dict)
    last_date: dict[str, date] = field(default_factory=dict)
    # Courses restantes avec K renforcé, et facteur au retour
    boost_left: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class RaceStep:
    ranked: list[RankedEntry]
    rows: dict[str, EloResultRow]
    k_by_driver: dict[str, float]
    weight_by_driver: dict[str, float]
    # ELO avant course après effet d'absence (sert à l'évaluation)
    before: dict[str, float]
    returning: set[str]


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def entry_weights(entries: list[RaceEntry], params: DriverEloParams) -> dict[str, float]:
    """Poids de chaque pilote dans la course (1 = normal)."""
    max_laps = max((e.laps or 0) for e in entries) if entries else 0
    weights: dict[str, float] = {}
    for e in entries:
        if classify_dnf(e.position_raw, e.reason_retired) != "mechanical_dnf":
            weights[e.driver_id] = 1.0
            continue
        w = params.mechanical_dnf_weight
        if params.mechanical_dnf_weight_by_laps and max_laps > 0:
            w *= min(1.0, (e.laps or 0) / max_laps)
        weights[e.driver_id] = w
    return weights


def _apply_absence(
    state: DriverEloState, driver_id: str, race_date: date | None, params: DriverEloParams
) -> bool:
    """Applique l'effet d'absence ; retourne True si le pilote revient d'absence."""
    last = state.last_date.get(driver_id)
    if race_date is None or last is None or params.absence_min_days <= 0:
        return False
    gap_days = (race_date - last).days
    if gap_days < params.absence_min_days:
        return False

    if params.absence_decay_per_year > 0:
        years = gap_days / 365.25
        keep = (1.0 - params.absence_decay_per_year) ** years
        r = state.ratings[driver_id]
        state.ratings[driver_id] = params.initial_elo + (r - params.initial_elo) * keep
    if params.return_k_races > 0 and params.return_k_boost != 1.0:
        state.boost_left[driver_id] = params.return_k_races
    return True


def _k_for(state: DriverEloState, driver_id: str, params: DriverEloParams) -> float:
    left = state.boost_left.get(driver_id, 0)
    if left <= 0 or params.return_k_races <= 0:
        return params.k
    # Boost plein à la 1re course, puis décroissance linéaire vers 1
    frac = left / params.return_k_races
    return params.k * (1.0 + (params.return_k_boost - 1.0) * frac)


def step_race(
    state: DriverEloState,
    entries: list[RaceEntry],
    race_date_str: str,
    params: DriverEloParams,
) -> RaceStep:
    """Met à jour l'état avec une course et retourne le détail."""
    weights = entry_weights(entries, params)
    kept = [e for e in entries if weights[e.driver_id] > 0]
    ranked = rank_entries(kept)
    race_date = _parse_date(race_date_str)

    returning: set[str] = set()
    for re_entry in ranked:
        d = re_entry.entry.driver_id
        state.ratings.setdefault(d, params.initial_elo)
        if _apply_absence(state, d, race_date, params):
            returning.add(d)

    driver_ids = [r.entry.driver_id for r in ranked]
    before = {d: state.ratings[d] for d in driver_ids}
    k_by_driver = {d: _k_for(state, d, params) for d in driver_ids}

    n = len(ranked)
    rows: dict[str, EloResultRow] = {}
    if n >= 2:
        actual = dict.fromkeys(driver_ids, 0.0)
        expected = dict.fromkeys(driver_ids, 0.0)
        weight_sum = dict.fromkeys(driver_ids, 0.0)
        for i in range(n):
            di = driver_ids[i]
            for j in range(i + 1, n):
                dj = driver_ids[j]
                w = weights[di] * weights[dj]
                exp_i = expected_score(before[di], before[dj], scale=params.scale)
                out_i = outcome(ranked[i], ranked[j])
                expected[di] += w * exp_i
                expected[dj] += w * (1.0 - exp_i)
                actual[di] += w * out_i
                actual[dj] += w * (1.0 - out_i)
                weight_sum[di] += w
                weight_sum[dj] += w
        for d in driver_ids:
            # Moyennes pondérées : un adversaire de faible poids compte peu,
            # et un pilote de faible poids bouge peu (facteur weights[d]).
            # Avec tous les poids à 1, identique au calcul historique.
            denom = weight_sum[d] or 1.0
            s = actual[d] / denom
            e = expected[d] / denom
            delta = k_by_driver[d] * weights[d] * (s - e)
            state.ratings[d] = before[d] + delta
            rows[d] = EloResultRow(
                driver_id=d,
                elo_before=before[d],
                elo_after=state.ratings[d],
                elo_delta=delta,
                actual_score=s,
                expected_score=e,
            )

    for d in driver_ids:
        if race_date is not None:
            state.last_date[d] = race_date
        if state.boost_left.get(d, 0) > 0:
            state.boost_left[d] -= 1

    return RaceStep(
        ranked=ranked,
        rows=rows,
        k_by_driver=k_by_driver,
        weight_by_driver=weights,
        before=before,
        returning=returning,
    )
