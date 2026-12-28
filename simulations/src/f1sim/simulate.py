"""Moteur de simulation d'une course, tour par tour, vectorise sur N runs Monte Carlo.

Le parallelisme se fait sur les N simulations (tableaux de forme (N, n_pilotes)):
chaque tour ne fait que des operations vectorielles numpy (ou cupy si
F1SIM_BACKEND=cupy, pour tourner sur le GPU).

Modele d'un tour (temps au tour d'un pilote):
    temps = base_circuit + pace_voiture + pace_pilote
          + deg_circuit * age_pneus * tyre_mgmt_pilote      (degradation des pneus)
          - fuel_effect * tour                               (effet carburant)
          + air_sale (si < dirty_air_window du devant)       (turbulences)
          - drs_gain (si < drs_window et plus rapide)        (DRS)
          + pit_loss (si arret au stand ce tour)
          + sc_delta (sous safety car)
          + bruit gaussien * consistency_pilote
Les ecarts au pilote de devant evoluent de la difference de temps au tour;
un depassement a lieu avec une probabilite qui depend de l'avantage de rythme,
du DRS, de la difficulte de depassement du circuit et du skill des pilotes.
"""
from __future__ import annotations

import os

import numpy as np


def get_xp():
    """numpy par defaut; cupy si F1SIM_BACKEND=cupy (GPU)."""
    backend = os.environ.get("F1SIM_BACKEND", "numpy").lower()
    if backend == "cupy":
        import cupy as cp
        return cp
    return np


class SimParams:
    """Parametres lus depuis params/*.json."""

    def __init__(self, drivers: dict, cars: dict, engines: dict, circuits: dict, glob: dict):
        self.drivers = drivers
        self.cars = cars
        self.engines = engines
        self.circuits = circuits
        self.glob = glob

    @classmethod
    def load(cls, params_dir) -> "SimParams":
        import json
        from pathlib import Path
        p = Path(params_dir)
        return cls(
            json.loads((p / "drivers.json").read_text(encoding="utf-8")),
            json.loads((p / "cars.json").read_text(encoding="utf-8")),
            json.loads((p / "engines.json").read_text(encoding="utf-8")),
            json.loads((p / "circuits.json").read_text(encoding="utf-8")),
            json.loads((p / "global.json").read_text(encoding="utf-8")),
        )


def build_vectors(params: SimParams, driver_ids: list[str], car_of: dict[str, str],
                  ctor_eng: dict[str, str], scenario: dict | None = None,
                  round_number: int | None = None) -> dict[str, np.ndarray]:
    """Vecteurs (n_pilotes,) de parametres. Convention: un offset negatif = plus rapide.

    scenario (what-if): {"driver_delta": {pilote: +0.150}, "car_delta": {ecurie: ...},
                         "engine_delta": {moteur: ...}} en secondes/lap.
    round_number: applique la courbe de developpement de la voiture
                  (dev_per_round_s * (round - season_mean_round)).
    """
    n = len(driver_ids)
    pace_race = np.array([params.drivers[d]["pace_race_s"] for d in driver_ids], dtype=float)
    pace_quali = np.array([params.drivers[d]["pace_quali_s"] for d in driver_ids], dtype=float)
    cons = np.array([params.drivers[d]["consistency_s"] for d in driver_ids], dtype=float)
    cons_q = np.array([params.drivers[d]["consistency_quali_s"] for d in driver_ids], dtype=float)
    tyre = np.array([params.drivers[d]["tyre_mgmt"] for d in driver_ids], dtype=float)
    start = np.array([params.drivers[d]["start_skill"] for d in driver_ids], dtype=float)
    ovk = np.array([params.drivers[d]["overtake_skill"] for d in driver_ids], dtype=float)
    ovk = (ovk - ovk.mean()) / (ovk.std() + 1e-9)  # z-score
    dnf = np.array([params.drivers[d]["dnf_rate"] for d in driver_ids], dtype=float)
    car_pace = np.array([params.cars[car_of[d]]["chassis_pace_s"] + params.cars[car_of[d]]["engine_pace_s"]
                         for d in driver_ids], dtype=float)
    car_quali = np.array([params.cars[car_of[d]]["quali_pace_s"] for d in driver_ids], dtype=float)
    if round_number is not None:
        mean_r = params.glob.get("season_mean_round", 12.5)
        dr = float(round_number) - float(mean_r)
        car_pace = car_pace + np.array(
            [params.cars[car_of[d]].get("dev_per_round_s", 0.0) for d in driver_ids],
            dtype=float) * dr + np.array(
            [params.cars[car_of[d]].get("dev2_per_round2_s", 0.0) for d in driver_ids],
            dtype=float) * dr * dr
        car_quali = car_quali + np.array(
            [params.cars[car_of[d]].get("quali_dev_per_round_s", 0.0) for d in driver_ids],
            dtype=float) * dr
    car_dnf = np.array([params.cars[car_of[d]]["dnf_rate_mechanical"] for d in driver_ids], dtype=float)
    pit_factor = np.array([params.cars[car_of[d]].get("pit_crew_factor", 1.0) for d in driver_ids], dtype=float)
    strat = np.array([params.cars[car_of[d]].get("strategy_skill", 0.0) for d in driver_ids], dtype=float)
    # Moteur sans aucun tour calibré (ex. Coloni-Subaru 1990, jamais préqualifiée) :
    # paramètres du moteur le plus lent de la saison
    slowest = max(params.engines.values(), key=lambda e: e["pace_s"])
    engine_of = {d: params.engines.get(ctor_eng[car_of[d]], slowest) for d in driver_ids}
    eng_pace = np.array([engine_of[d]["pace_s"] for d in driver_ids], dtype=float)
    eng_dnf = np.array([engine_of[d]["dnf_rate"] for d in driver_ids], dtype=float)
    if scenario:
        for d, delta in scenario.get("driver_delta", {}).items():
            if d in driver_ids:
                i = driver_ids.index(d)
                pace_race[i] += delta
                pace_quali[i] += delta
        for ctor, delta in scenario.get("car_delta", {}).items():
            for i, d in enumerate(driver_ids):
                if car_of[d] == ctor:
                    car_pace[i] += delta
                    car_quali[i] += delta
        for eng, delta in scenario.get("engine_delta", {}).items():
            for i, d in enumerate(driver_ids):
                if ctor_eng[car_of[d]] == eng:
                    car_pace[i] += delta
                    car_quali[i] += delta
                    eng_pace[i] += delta
    return {
        "pace_race": pace_race, "pace_quali": pace_quali, "cons": cons, "cons_q": cons_q,
        "tyre": tyre, "start": start, "ovk": ovk, "dnf": dnf,
        "car_pace": car_pace, "car_quali": car_quali, "car_dnf": car_dnf,
        "pit_factor": pit_factor, "strat": strat,
        "eng_pace": eng_pace, "eng_dnf": eng_dnf,
    }


def simulate_qualifying(xp, rng, circuit: dict, vec: dict, n_runs: int,
                        noise_q: float = 0.6, rain_enabled: bool = True) -> np.ndarray:
    """Grille (n_runs, n): grid[:, p] = index du pilote en position p+1."""
    n = len(vec["pace_quali"])
    rain = (rng.random(n_runs) < circuit.get("rain_prob", 0.03)) if rain_enabled else xp.zeros(n_runs, dtype=bool)
    pace = vec["car_quali"][None, :] + vec["pace_quali"][None, :]
    if bool(rain.any()):
        pace = xp.where(rain[:, None], pace * 0.7, pace)  # la pluie resserre la grille
    q = (circuit["quali_base_s"] + pace
         + rng.standard_normal((n_runs, n)) * vec["cons_q"][None, :] * noise_q
         * xp.where(rain[:, None], 1.5, 1.0))
    return xp.argsort(q, axis=1)


def simulate_race(xp, rng, circuit: dict, laps: int, grid, vec: dict, params: SimParams,
                  n_runs: int, points: list[int], is_sprint: bool = False):
    """Simule une course. Retourne (positions, points, fastest_lap_driver_idx).

    positions: (n_runs, n) index pilote par position finale (morts a la fin)
    points:    (n_runs, n) points marques par chaque pilote (index pilote)
    """
    g = params.glob
    nd = grid.shape[1]
    rows = xp.arange(n_runs)
    order = grid.copy()
    gap = xp.zeros((n_runs, nd))
    alive = xp.ones((n_runs, nd), dtype=bool)
    tyre_age = xp.zeros((n_runs, nd), dtype=xp.int32)
    stops = xp.zeros((n_runs, nd), dtype=xp.int32)

    comps = list(g["compound_probs"].keys())
    probs = np.array([g["compound_probs"][c] for c in comps], dtype=float)
    probs = probs / probs.sum()
    compound = rng.choice(len(comps), size=(n_runs, nd), p=probs)
    stint_base = xp.array([g["stint_base"][c] for c in comps], dtype=float)
    strat_c = xp.clip(vec["strat"][None, :], -2.0, 2.0)  # skill strategie de l'écurie
    # bonne strategie = fenetre de stand plus courte (pneus plus frais) et plus souvent 2 arrets
    target = stint_base[compound] * (0.85 + 0.3 * rng.random((n_runs, nd))) * (1.0 - 0.10 * strat_c)
    n_stops_plan = xp.where(rng.random((n_runs, nd)) < 0.35 + 0.10 * strat_c, 2, 1)
    dnf_scale = g.get("dnf_scale", 1.0)
    noise_scale = g.get("noise_scale", 1.0)
    dnf_rate_lap = dnf_scale * (vec["dnf"] + vec["car_dnf"] + vec["eng_dnf"] * 0.5) / max(laps, 1)
    sc_remaining = xp.zeros(n_runs, dtype=xp.int32)

    deg = circuit["deg_per_lap_s"] * g.get("deg_scale", 1.0)
    pit_loss = circuit["pit_loss_s"]
    fuel = circuit["fuel_effect_s"]
    ovdiff = circuit["overtake_difficulty"]
    sc_prob = circuit["sc_prob_per_lap"]
    base = circuit["base_lap_s"]

    # --- pluie: tiree une fois par run pour toute la course ---
    if g.get("rain_enabled", 1):
        rain = rng.random(n_runs) < circuit.get("rain_prob", 0.03)
    else:
        rain = xp.zeros(n_runs, dtype=bool)
    rain_c = xp.where(rain, g.get("rain_pace_compression", 0.55), 1.0)[:, None]   # resserre les ecarts de rythme
    rain_n = xp.where(rain, g.get("rain_noise_mult", 1.6), 1.0)[:, None]           # plus de bruit
    rain_sc = xp.where(rain, g.get("rain_sc_mult", 3.0), 1.0)                      # plus de SC
    rain_deg = xp.where(rain, g.get("rain_deg_mult", 0.6), 1.0)[:, None]           # pneus pluie

    fl_time = xp.full((n_runs,), xp.inf)
    fl_driver = xp.zeros(n_runs, dtype=xp.int32)

    for lap in range(1, laps + 1):
        # --- safety car
        if lap > 1:
            start_sc = (sc_remaining <= 0) & (rng.random(n_runs) < sc_prob * rain_sc)
            dur = g["sc_laps_min"] + (rng.random(n_runs) * (g["sc_laps_max"] - g["sc_laps_min"])).astype(xp.int32)
            sc_remaining = xp.where(start_sc, dur, sc_remaining)
        sc_this = sc_remaining > 0
        sc_remaining = xp.maximum(sc_remaining - 1, 0)
        if bool(sc_this.any()):
            gap = xp.where(sc_this[:, None], gap * g["sc_gap_compression"], gap)

        # --- arrets au stand
        can_pit = (stops < n_stops_plan) & (tyre_age >= target) & ((laps - lap) > 8) & alive
        if bool(sc_this.any()):
            can_pit = can_pit | (sc_this[:, None] & (stops < g["max_stops"]) & (tyre_age > 6) & alive)
        pit_now = can_pit
        rem = laps - lap
        new_comp = xp.where(rem > 30, 2, xp.where(rem > 15, 1,
                                                   xp.where(rng.random((n_runs, nd)) < 0.5, 0, 1)))
        compound = xp.where(pit_now, new_comp, compound)
        target = xp.where(pit_now, stint_base[new_comp] * (0.85 + 0.3 * rng.random((n_runs, nd))), target)
        stops = stops + pit_now.astype(xp.int32)

        # --- temps au tour (colonnes indexees par pilote)
        pace_sum = vec["car_pace"][None, :] + vec["pace_race"][None, :]
        lt = (base + pace_sum * rain_c
              + deg * rain_deg * tyre_age * vec["tyre"][None, :]
              - fuel * lap
              + rng.standard_normal((n_runs, nd)) * vec["cons"][None, :] * noise_scale * rain_n)
        # air sale + DRS entre voisins
        if nd > 1:
            ahead_idx = order[:, :-1]          # (n, nd-1) index pilote du devant
            beh_idx = order[:, 1:]
            gap_beh = gap[:, 1:]
            lt_beh = xp.take_along_axis(lt, beh_idx, axis=1)
            lt_ahead = xp.take_along_axis(lt, ahead_idx, axis=1)
            dirty = gap_beh < g["dirty_air_window_s"]
            pen = g["dirty_air_penalty_s"] * (1 - xp.clip(gap_beh / g["dirty_air_window_s"], 0, 1)) * (1 + 0.6 * ovdiff)
            pen = xp.where(dirty, pen * xp.where(rain[:, None], 0.5, 1.0), 0.0)  # air sale moindre sous la pluie
            drs = (gap_beh < g["drs_window_s"]) & (lt_beh < lt_ahead) & (~rain[:, None])  # pas de DRS sous la pluie
            gain = xp.where(drs, g["drs_gain_s"], 0.0)
            add = pen - gain
            idx0 = xp.broadcast_to(rows[:, None], beh_idx.shape)
            lt = lt.copy()
            xp.add.at(lt, (idx0, beh_idx), add)
        # effet depart: le skill de depart fait gagner/perdre des places au tour 1
        if lap == 1:
            lt = lt + xp.clip(-vec["start"][None, :] * 0.4, -1.0, 1.0) * (rng.random((n_runs, nd)) < 0.5)
        # pit stop, safety car, out-lap
        lt = lt + pit_now * pit_loss * vec["pit_factor"][None, :] * xp.where(sc_this[:, None], 0.7, 1.0) \
            + pit_now * 0.5 * rng.standard_normal((n_runs, nd))
        lt = lt + sc_this[:, None] * g["sc_delta_s"]
        lt = lt + ((tyre_age == 0) & (lap > 1)) * 0.8
        lt = xp.where(alive, lt, 1e9)

        # --- tour le plus rapide
        if not is_sprint:
            lap_min = lt.min(axis=1)
            who = lt.argmin(axis=1)
            better = lap_min < fl_time
            fl_time = xp.where(better, lap_min, fl_time)
            fl_driver = xp.where(better, who, fl_driver)

        # --- ecarts et depassements, de l'avant vers l'arriere
        if nd > 1:
            for p in range(1, nd):
                a = order[:, p - 1]
                b = order[:, p]
                lt_a = lt[rows, a]
                lt_b = lt[rows, b]
                delta = lt_a - lt_b                      # >0: b est plus rapide que a
                new_gap = gap[:, p] - delta              # b plus rapide => l'ecart fond
                pace_adv = xp.clip(delta, 0, None)
                p_over = g["overtake_base_prob"] + g["overtake_pace_gain"] * pace_adv
                p_over = p_over * (1 - 0.55 * ovdiff)
                p_over = xp.where(gap[:, p] < g["drs_window_s"], p_over * 1.8, p_over)
                p_over = p_over * (1 + 0.20 * vec["ovk"][b] - 0.15 * vec["ovk"][a])
                p_over = xp.clip(p_over, 0.0, 0.95)
                p_over = xp.where(sc_this, 0.0, p_over)
                both_alive = alive[rows, a] & alive[rows, b]
                success = (rng.random(n_runs) < p_over) & (new_gap < 0) & both_alive
                fail = (new_gap < 0) & ~success & both_alive
                new_gap = xp.where(fail, 0.25 + 0.1 * rng.random(n_runs), new_gap)
                order = order.copy()
                order[:, p - 1] = xp.where(success, b, a)
                order[:, p] = xp.where(success, a, b)
                gap[:, p] = xp.where(success, xp.clip(-new_gap, 0.05, 5.0), new_gap)

        # --- abandons: on compacte l'ordre (morts a la fin) et on leur переда leur ecart
        dead = alive & (rng.random((n_runs, nd)) < dnf_rate_lap[None, :])
        if bool(dead.any()):
            alive = alive & ~dead
            dead_gap = xp.where(dead, gap, 0.0)
            c = xp.cumsum(dead_gap, axis=1)
            prev_c = xp.concatenate([xp.zeros((n_runs, 1)), c[:, :-1]], axis=1)
            gap = xp.where(alive, gap + prev_c, gap)
            key = (~alive).astype(xp.int32) * nd + xp.arange(nd)[None, :]
            rank = xp.argsort(key, axis=1, kind="stable")
            order = xp.take_along_axis(order, rank, axis=1)
            gap = xp.take_along_axis(gap, rank, axis=1)
            gap[:, 0] = 0.0

        tyre_age = tyre_age + 1
        tyre_age = xp.where(pit_now, 0, tyre_age)

    # --- classement final et points
    positions = order
    points_arr = xp.zeros((n_runs, nd))
    for p in range(min(len(points), nd)):
        points_arr[rows, positions[:, p]] = xp.where(alive[rows, positions[:, p]], points[p], 0.0)
    if not is_sprint and g.get("points_fastest_lap"):
        fl_pos = xp.zeros(n_runs, dtype=xp.int32)
        for p in range(nd):
            fl_pos = fl_pos + (positions[:, p] == fl_driver) * p
        points_arr[rows, fl_driver] += xp.where(fl_pos < 10, g["points_fastest_lap"], 0)

    return positions, points_arr, fl_driver
