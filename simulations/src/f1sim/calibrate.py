"""Calibre les parametres de la simulation a partir des donnees 2025 reelles.

Produit params/drivers.json, cars.json, engines.json, circuits.json, global.json
et calibration_fit.json.

Methode:
  - regression OLS sur les tours propres (hors tour 1, stands, SC, aberrants):
    temps ~ circuit + pilote + age_pneus (+ interactions pilote*age, circuit*age),
    apres retrait d'un effet carburant a priori (FUEL_PRIOR s/tour).
  - la performance "pilote" absorbe sa voiture (1 pilote = 1 voiture en 2025);
    on decompose ensuite: voiture = moyenne ponderee des pilotes de l'ecurie,
    pilote = ecart a sa propre ecurie. Le moteur (1:1 avec le chassis en 2025)
    prend une part conventionnelle ENGINE_SHARE de la performance voiture.
  - qualifs: meme approche sur les meilleurs temps de qualif.
  - circuits: base (mediane), pit loss (duree mediane + marge), degradation
    (pente des stints + effet carburant), difficulte de depassement (taux observe
    de changements de position), proba de SC (tours lents observes, cappee).

Usage: python -m f1sim.calibrate
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
PARAMS = ROOT / "params"

FUEL_PRIOR = 0.06      # s/lap gagnes quand le reservoir se vide (pente brute des stints ~ -0.048)
ENGINE_SHARE = 0.35    # part moteur conventionnelle (mode "share")
# mode "data": split moteur/chassis identifie par les moteurs PARTAGES entre ecuries:
# effet moteur e = moyenne des car_eff des ecuries utilisant e, moins la moyenne globale
# des voitures (contrainte: moyenne des effets moteurs = 0). Somme chassis+moteur inchangee.
ENGINE_MODE = os.environ.get("F1SIM_ENGINE_MODE", "data")  # "data" ou "share"
OVERTAKE_CAP = float(os.environ.get("F1SIM_OVERTAKE_CAP", "1.3"))  # plafond de overtake_difficulty
MECHANICAL_ENGINE = ("engine", "gearbox", "hydraulics", "electronics", "exhaust",
                     "driveshaft", "transmission", "clutch", "fuel", "oil leak", "pneumatics")


def design_matrix(df, dummies, covariates, interactions=()):
    """Construit X (avec intercept) et la liste des noms de colonnes."""
    cols, names = [np.ones(len(df))], ["intercept"]
    for c in covariates:
        cols.append(df[c].values.astype(float))
        names.append(c)
    for d in dummies:
        for cat in sorted(df[d].unique()):
            cols.append((df[d].values == cat).astype(float))
            names.append(f"{d}_{cat}")
    for a, b in interactions:
        for cat in sorted(df[a].unique()):
            cols.append((df[a].values == cat).astype(float) * df[b].values.astype(float))
            names.append(f"{a}_{cat}*{b}")
    return np.column_stack(cols), names


def fit_ols(X, y):
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return coef


def extract(coef, names, prefix):
    out = {}
    for n, v in zip(names, coef):
        if n.startswith(prefix + "_") and "*" not in n:
            out[n[len(prefix) + 1:]] = float(v)
    return out


def main():
    PARAMS.mkdir(exist_ok=True)
    laps = pd.read_csv(PROC / "laps.csv")
    flags = pd.read_csv(PROC / "lap_flags.csv")
    races = pd.read_csv(PROC / "races.csv")
    circuits = pd.read_csv(PROC / "circuits.csv")
    entrants = pd.read_csv(PROC / "entrants.csv")
    quali = pd.read_csv(PROC / "qualifying.csv")
    grid = pd.read_csv(PROC / "grid.csv")
    results = pd.read_csv(PROC / "results.csv")
    pits = pd.read_csv(PROC / "pitstops.csv")

    for c in ["round", "lap", "position", "time_s"]:
        laps[c] = pd.to_numeric(laps[c], errors="coerce")
    for c in ["round", "lap", "is_lap1", "is_pit_in", "is_pit_out", "is_sc", "tyre_age"]:
        flags[c] = pd.to_numeric(flags[c], errors="coerce")
    for c in ["round", "position", "best_s", "q1_s", "q2_s", "q3_s"]:
        quali[c] = pd.to_numeric(quali[c], errors="coerce")
    for c in ["round", "position", "laps", "points", "grid_position", "retired", "gap_s"]:
        results[c] = pd.to_numeric(results[c], errors="coerce")
    for c in ["round", "position", "grid_position", "grid_penalty", "quali_time_s"]:
        grid[c] = pd.to_numeric(grid[c], errors="coerce")
    for c in ["round", "laps", "sprint"]:
        races[c] = pd.to_numeric(races[c], errors="coerce")
    for c in ["round", "stop", "lap", "duration_s"]:
        pits[c] = pd.to_numeric(pits[c], errors="coerce")

    df = laps.merge(flags.drop(columns=["position", "time_s", "_slow"]),
                    on=["round", "lap", "driver_id"], how="left")
    df = df.merge(races[["round", "circuit_id", "circuit_type", "laps"]].rename(
        columns={"laps": "total_laps"}), on="round", how="left")
    df = df.merge(entrants[["round", "driver_id", "constructor_id", "engine_id"]],
                  on=["round", "driver_id"], how="left")

    med = df.groupby(["round", "driver_id"])["time_s"].transform("median")
    clean = df[
        df["time_s"].notna()
        & (df["is_lap1"] == 0) & (df["is_pit_in"] == 0) & (df["is_pit_out"] == 0) & (df["is_sc"] == 0)
        & (df["time_s"] < med + 8) & (df["time_s"] > med - 5)
    ].copy()
    clean["time_adj"] = clean["time_s"] + FUEL_PRIOR * clean["lap"]
    clean["round_c"] = clean["round"] - float(clean["round"].mean())
    clean["round_c2"] = clean["round_c"] ** 2
    print(f"tours propres pour le fit: {len(clean)} / {len(df)}")

    # ---------- fit pace course ----------
    # round_c (lineaire) et round_c2 (quadratique) en interaction avec constructor_id =
    # courbe de developpement de chaque voiture au fil de la saison, centree sur la moyenne
    X, names = design_matrix(clean, ["circuit_id", "driver_id"], ["tyre_age", "round_c", "round_c2"],
                             interactions=[("driver_id", "tyre_age"), ("circuit_id", "tyre_age"),
                                           ("constructor_id", "round_c"), ("constructor_id", "round_c2")])
    y = clean["time_adj"].values
    coef = fit_ols(X, y)
    resid = y - X @ coef

    driver_combined = extract(coef, names, "driver_id")
    driver_deg = {n.split("*")[0][len("driver_id_"):]: float(v) for n, v in zip(names, coef)
                  if n.startswith("driver_id_") and "*" in n}
    car_dev = {n.split("*")[0][len("constructor_id_"):]: float(v) for n, v in zip(names, coef)
               if n.startswith("constructor_id_") and "*round_c" in n and "round_c2" not in n}
    car_dev2 = {n.split("*")[0][len("constructor_id_"):]: float(v) for n, v in zip(names, coef)
                if n.startswith("constructor_id_") and "*round_c2" in n}
    season_mean_round = round(float(clean["round"].mean()), 3)
    deg_coef = float(coef[names.index("tyre_age")])
    mean_deg = deg_coef + float(np.mean(list(driver_deg.values()))) if driver_deg else deg_coef

    seat_laps = clean.groupby(["constructor_id", "driver_id"]).size()
    ctor_of_drv = entrants.drop_duplicates("driver_id").set_index("driver_id")["constructor_id"].to_dict()
    car_eff: dict[str, float] = {}
    for ctor in entrants["constructor_id"].unique():
        num, den = 0.0, 0
        for d in entrants[entrants["constructor_id"] == ctor]["driver_id"].unique():
            w = int(seat_laps.get((ctor, d), 0))
            num += w * driver_combined.get(d, 0.0)
            den += w
        car_eff[ctor] = num / max(den, 1)

    eng_of_ctor = entrants.drop_duplicates("constructor_id").set_index("constructor_id")["engine_id"].to_dict()
    ctor_of_eng: dict[str, list] = {}
    for c, e in eng_of_ctor.items():
        ctor_of_eng.setdefault(e, []).append(c)
    if ENGINE_MODE == "data":
        mean_car = float(np.mean(list(car_eff.values())))
        engine_pace = {e: float(np.mean([car_eff[c] for c in cs])) - mean_car
                       for e, cs in ctor_of_eng.items()}
    else:
        engine_pace = {e: ENGINE_SHARE * float(np.mean([car_eff[c] for c in cs]))
                       for e, cs in ctor_of_eng.items()}

    drivers = {}
    for d in sorted(entrants["driver_id"].unique()):
        ctor = ctor_of_drv.get(d)
        comb = driver_combined.get(d, 0.0)
        n_races = int(entrants[entrants["driver_id"] == d]["round"].nunique())
        ret = results[(results["driver_id"] == d) & (results["retired"] == 1)]
        drivers[d] = {
            "pace_race_s": round(comb - car_eff.get(ctor, 0.0), 4),
            "consistency_s": 0.0,
            "tyre_mgmt": round((driver_deg.get(d, 0.0) + deg_coef) / mean_deg, 4) if mean_deg else 1.0,
            "dnf_rate": round(len(ret) / max(n_races, 1), 4),
        }
    clean["_resid"] = resid
    for d, v in clean.groupby("driver_id")["_resid"].std().items():
        if d in drivers:
            drivers[d]["consistency_s"] = round(float(v), 4)

    # ---------- qualifs ----------
    q = quali.dropna(subset=["best_s"]).merge(
        races[["round", "circuit_id"]], on="round", how="left")
    q["round_c"] = q["round"] - float(q["round"].mean())
    # developpement en qualif: pente propre a chaque ecurie selon la manche
    Xq, nq = design_matrix(q, ["circuit_id", "driver_id"], ["round_c"],
                           interactions=[("constructor_id", "round_c")])
    cq = fit_ols(Xq, q["best_s"].values)
    q_combined = extract(cq, nq, "driver_id")
    q_dev = {n.split("*")[0][len("constructor_id_"):]: float(v) for n, v in zip(nq, cq)
             if n.startswith("constructor_id_") and "*round_c" in n}
    seat_q = q.groupby(["constructor_id", "driver_id"]).size()
    q_car: dict[str, float] = {}
    for ctor in entrants["constructor_id"].unique():
        num, den = 0.0, 0
        for d in entrants[entrants["constructor_id"] == ctor]["driver_id"].unique():
            w = int(seat_q.get((ctor, d), 0))
            num += w * q_combined.get(d, 0.0)
            den += w
        q_car[ctor] = num / max(den, 1)
    q["_resid"] = q["best_s"].values - Xq @ cq
    for d in sorted(entrants["driver_id"].unique()):
        ctor = ctor_of_drv.get(d)
        drivers[d]["pace_quali_s"] = round(q_combined.get(d, 0.0) - q_car.get(ctor, 0.0), 4)
        sub = q[q["driver_id"] == d]["_resid"]
        drivers[d]["consistency_quali_s"] = round(float(sub.std()), 4) if len(sub) > 1 else 0.5

    # ---------- start / overtake skill ----------
    gpos = {(int(r.round), r.driver_id): r.grid_position for r in grid.itertuples()}
    start_gain, race_gain = {}, {}
    lap1 = df[df["lap"] == 1]
    for (rnd, d), grp in lap1.groupby(["round", "driver_id"]):
        gp = gpos.get((int(rnd), d))
        if gp is not None and not pd.isna(grp["position"].iloc[0]):
            start_gain.setdefault(d, []).append(gp - float(grp["position"].iloc[0]))
    for r in results.itertuples():
        gp = gpos.get((int(r.round), r.driver_id))
        if gp is not None and not pd.isna(r.position):
            race_gain.setdefault(r.driver_id, []).append(gp - float(r.position))
    sg = pd.Series({d: float(np.mean(v)) for d, v in start_gain.items()}).reindex(
        sorted(entrants["driver_id"].unique())).fillna(0.0)
    rg = pd.Series({d: float(np.mean(v)) for d, v in race_gain.items()}).reindex(
        sorted(entrants["driver_id"].unique())).fillna(0.0)
    sg = (sg - sg.mean()) / (sg.std() + 1e-9)
    rg = (rg - rg.mean()) / (rg.std() + 1e-9)
    sg = sg.fillna(0.0)
    rg = rg.fillna(0.0)
    for d in drivers:
        drivers[d]["start_skill"] = round(float(sg.get(d, 0.0)), 4)
        drivers[d]["overtake_skill"] = round(float(rg.get(d, 0.0)), 4)

    # ---------- voitures & moteurs ----------
    cars = {}
    for ctor in sorted(eng_of_ctor):
        e = eng_of_ctor[ctor]
        cars[ctor] = {
            "chassis_pace_s": round(car_eff.get(ctor, 0.0) - engine_pace.get(e, 0.0), 4),
            "engine_pace_s": round(engine_pace.get(e, 0.0), 4),
            "quali_pace_s": round(q_car.get(ctor, 0.0), 4),
            "dev_per_round_s": round(car_dev.get(ctor, 0.0), 5),
            "dev2_per_round2_s": round(car_dev2.get(ctor, 0.0), 6),
            "quali_dev_per_round_s": round(q_dev.get(ctor, 0.0), 5),
            "dnf_rate_mechanical": 0.0,
        }
    ret = results[results["retired"] == 1].copy()
    ret["reason"] = ret["retired_reason"].fillna("").str.lower()
    eng_dnf = ret[ret["reason"].str.contains("|".join(MECHANICAL_ENGINE), na=False)] \
        .groupby("engine_id").size().to_dict()
    ctor_races = entrants.drop_duplicates(["round", "constructor_id"]).groupby("constructor_id").size().to_dict()
    engines = {}
    for e in sorted(set(eng_of_ctor.values())):
        engines[e] = {
            "pace_s": round(engine_pace.get(e, 0.0) / (ENGINE_SHARE if ENGINE_MODE == "share" else 1.0), 4),
            "dnf_rate": round(float(eng_dnf.get(e, 0)) /
                              max(sum(ctor_races.get(c, 0) for c in ctor_of_eng.get(e, [])), 1), 4),
        }
    for c in cars:
        mech = ret[(ret["constructor_id"] == c)
                   & (~ret["reason"].str.contains("|".join(MECHANICAL_ENGINE), na=False))]
        cars[c]["dnf_rate_mechanical"] = round(float(len(mech)) / 2.0 / max(ctor_races.get(c, 1), 1), 4)

    # ---------- equipe: rapidite des stands & qualite de strategie ----------
    pits_c = pits.merge(entrants[["round", "driver_id", "constructor_id"]],
                        on=["round", "driver_id"], how="left").dropna(subset=["duration_s"])
    glob_med = float(pits_c["duration_s"].median())
    crew = (pits_c.groupby("constructor_id")["duration_s"].median() / max(glob_med, 1e-9)).to_dict()
    # strategie: ecart entre la longueur reelle des stints et la cible ideale
    # (moyenne des stint_base ponderes par compound_probs), par ecurie
    target_stint = (0.25 * 18 + 0.45 * 28 + 0.30 * 38)
    cl2 = clean.copy()
    cl2["stint"] = cl2.groupby(["round", "driver_id"])["is_pit_in"].cumsum()
    lens = []
    for (rnd, drv), st in cl2.groupby(["round", "driver_id"]):
        pl = sorted(st[st["is_pit_in"] == 1]["lap"].astype(int).tolist())
        bounds = [0] + pl + [int(st["lap"].max()) + 1]
        for a, b in zip(bounds[:-1], bounds[1:]):
            lens.append((drv, b - a))
    len_df = pd.DataFrame(lens, columns=["driver_id", "len"])
    len_df = len_df.merge(entrants.drop_duplicates("driver_id")[["driver_id", "constructor_id"]],
                          on="driver_id", how="left")
    regret = len_df.assign(r=lambda d: (d["len"] - target_stint).abs()).groupby("constructor_id")["r"].mean()
    rz = (regret - regret.mean()) / (regret.std() + 1e-9)
    for c in cars:
        cars[c]["pit_crew_factor"] = round(float(np.clip(crew.get(c, 1.0), 0.90, 1.10)), 3)
        cars[c]["strategy_skill"] = round(float(-rz.get(c, 0.0)), 3)  # negatif du regret, z-score

    # ---------- pluie: proba par manche detectee dans les temps ----------
    qbest = quali.dropna(subset=["best_s"]).groupby("round")["best_s"].min()
    rmed = clean.groupby("round")["time_s"].median()
    ratio = (rmed / qbest)
    rain_round = ((ratio - 1.10) / 0.06).clip(0.03, 1.0)
    print("pluie detectee (ratio course/quali -> rain_prob):")
    for rnd in sorted(rain_round.index):
        rd = races[races["round"] == rnd].iloc[0]
        print(f"  R{int(rnd):02d} {rd['race_dir']:22s} ratio={float(ratio[rnd]):.3f} rain_prob={float(rain_round[rnd]):.2f}")

    # ---------- circuits ----------
    cl = clean.copy()
    cl["stint"] = cl.groupby(["round", "driver_id"])["is_pit_in"].cumsum()
    slopes = []
    for (rnd, drv), st in cl.groupby(["round", "driver_id"]):
        for _, s in st.groupby("stint"):
            if len(s) >= 8 and s["tyre_age"].max() >= 8:
                x = s["tyre_age"].values.astype(float)
                yv = s["time_s"].values
                xm, ym = x.mean(), yv.mean()
                den = float(((x - xm) ** 2).sum())
                if den > 0:
                    slopes.append((int(rnd), float((x - xm) @ (yv - ym) / den)))
    sl = pd.DataFrame(slopes, columns=["round", "slope"])
    deg_round = sl.groupby("round")["slope"].median() + FUEL_PRIOR

    pit_loss = {}
    for _, r in races.iterrows():
        dur = pits[pits["round"] == r["round"]]["duration_s"].median()
        pit_loss[r["circuit_id"]] = float(dur) + 1.8 if pd.notna(dur) else 22.0
    # changements de position nets des tours de stand: un pilote qui rentre ou sort
    # des stands change de place sans depassement en piste, on ignore ces tours
    pos_changes = {}
    for rnd, grp in df.groupby("round"):
        piv = grp.pivot_table(index="lap", columns="driver_id", values="position")
        pitm = grp.assign(p=grp["is_pit_in"] + grp["is_pit_out"]).pivot_table(
            index="lap", columns="driver_id", values="p", aggfunc="max").fillna(0)
        diff = piv.diff().abs().mask(pitm > 0)
        ch = diff.sum(axis=1).drop(labels=[1], errors="ignore").dropna()
        laps_n = grp["lap"].max()
        pos_changes[rnd] = float(ch.sum() / max(laps_n - 1, 1))
    rates = list(pos_changes.values())
    rmin, rmax = min(rates), max(rates)
    base_lap = clean.groupby("circuit_id")["time_s"].median().to_dict()
    quali_base = q.groupby("circuit_id")["best_s"].median().to_dict()

    circuits_out = {}
    for _, r in races.iterrows():
        cid = r["circuit_id"]
        rate = pos_changes.get(r["round"], float(np.mean(rates)))
        norm = (rate - rmin) / (rmax - rmin) if rmax > rmin else 0.5
        type_prior = 0.25 if r["circuit_type"] == "STREET" else 0.0
        sc_laps = int(df[(df["round"] == r["round"]) & (df["is_sc"] == 1)]["lap"].nunique())
        c = circuits[circuits["circuit_id"] == cid].iloc[0]
        circuits_out[cid] = {
            "name": c["name"],
            "type": r["circuit_type"],
            "length_km": float(r["course_length_km"]),
            "laps": int(r["laps"]),
            "base_lap_s": round(float(base_lap.get(cid, 90.0)), 3),
            "quali_base_s": round(float(quali_base.get(cid, 75.0)), 3),
            "deg_per_lap_s": round(float(np.clip(deg_round.get(int(r["round"]), deg_coef + FUEL_PRIOR),
                                                 0.01, 0.12)), 5),
            "pit_loss_s": round(pit_loss[cid], 2),
            "overtake_difficulty": round(float(np.clip(1.0 - norm + type_prior, 0.05, OVERTAKE_CAP)), 3),
            "sc_prob_per_lap": round(float(np.clip(sc_laps / max(int(r["laps"]), 1), 0.002, 0.06)), 5),
            "fuel_effect_s": FUEL_PRIOR,
            "rain_prob": round(float(rain_round.get(int(r["round"]), 0.03)), 3),
        }

    # ---------- global ----------
    old_global = {}
    gp = PARAMS / "global.json"
    if gp.exists():
        old_global = json.loads(gp.read_text(encoding="utf-8"))
    known = ("season", "engine_share_assumption", "engine_split_mode", "fuel_prior_s_per_lap", "points_race",
             "points_fastest_lap", "points_sprint", "drs_window_s", "drs_gain_s",
             "dirty_air_window_s", "dirty_air_penalty_s", "sc_delta_s", "sc_gap_compression",
             "sc_laps_min", "sc_laps_max", "overtake_base_prob", "overtake_pace_gain",
             "min_stops", "max_stops", "stint_base", "compound_probs", "season_mean_round",
             "overtake_diff_cap", "rain_enabled", "rain_pace_compression", "rain_noise_mult",
             "rain_sc_mult", "rain_deg_mult")
    extra = {k: v for k, v in old_global.items() if k not in known}
    season_year = int(os.environ.get("F1SIM_SEASON", "2025"))
    # barèmes de points selon l'époque (simulation tour par tour à partir de 1996)
    if season_year >= 2010:
        points_race = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]
    else:
        points_race = [10, 8, 6, 5, 4, 3, 2, 1]  # 1991-2009
    points_fl = 1 if 2019 <= season_year <= 2024 else 0  # point du meilleur tour 2019-2024
    points_sprint = [8, 7, 6, 5, 4, 3, 2, 1] if season_year >= 2021 else [0] * 8
    global_params = {
        "season": season_year,
        "season_mean_round": season_mean_round,
        "overtake_diff_cap": OVERTAKE_CAP,
        "engine_share_assumption": ENGINE_SHARE,
        "engine_split_mode": ENGINE_MODE,
        "fuel_prior_s_per_lap": FUEL_PRIOR,
        "points_race": points_race,
        "points_fastest_lap": points_fl,
        "points_sprint": points_sprint,
        "drs_window_s": 1.0,
        "drs_gain_s": 0.45,
        "dirty_air_window_s": 1.2,
        "dirty_air_penalty_s": 0.35,
        "sc_delta_s": 2.5,
        "sc_gap_compression": 0.2,
        "sc_laps_min": 2,
        "sc_laps_max": 4,
        "overtake_base_prob": 0.35,
        "overtake_pace_gain": 0.55,
        "min_stops": 1,
        "max_stops": 3,
        "stint_base": {"SOFT": 18, "MEDIUM": 28, "HARD": 38},
        "compound_probs": {"SOFT": 0.25, "MEDIUM": 0.45, "HARD": 0.30},
        "rain_enabled": 1,
        "rain_pace_compression": 0.55,  # la pluie reduit les ecarts de rythme entre voitures
        "rain_noise_mult": 1.6,         # plus de chaos sous la pluie
        "rain_sc_mult": 3.0,            # plus de neutralisations sous la pluie
        "rain_deg_mult": 0.6,           # pneus pluie/inters degradent moins
    }
    global_params.update(extra)

    # valeur probable des pilotes (courbes de carrière sur les saisons passées) : les écarts
    # observé - retenu sont reportés sur la voiture. Les valeurs observées restent dans
    # drivers_observed.json (source de l'ajustement des saisons suivantes).
    from . import careers
    from .prepare_data import f1db_data_dir
    (PARAMS / "drivers_observed.json").write_text(json.dumps(drivers, indent=2, ensure_ascii=False), encoding="utf-8")
    careers_info = {"applied": False, "reason": "désactivé (F1SIM_CAREER_PRIOR=0)"}
    if careers.enabled():
        n_map = entrants.groupby("driver_id")["round"].nunique().to_dict()
        careers_info = careers.apply_career_prior(season_year, drivers, cars, ctor_of_drv, n_map,
                                                  str(f1db_data_dir()))
    (PARAMS / "careers.json").write_text(json.dumps(careers_info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"valeur probable pilotes: {'appliquée' if careers_info['applied'] else careers_info.get('reason')}")

    (PARAMS / "drivers.json").write_text(json.dumps(drivers, indent=2, ensure_ascii=False), encoding="utf-8")
    (PARAMS / "cars.json").write_text(json.dumps(cars, indent=2, ensure_ascii=False), encoding="utf-8")
    (PARAMS / "engines.json").write_text(json.dumps(engines, indent=2, ensure_ascii=False), encoding="utf-8")
    (PARAMS / "circuits.json").write_text(json.dumps(circuits_out, indent=2, ensure_ascii=False), encoding="utf-8")
    (PARAMS / "global.json").write_text(json.dumps(global_params, indent=2, ensure_ascii=False), encoding="utf-8")

    report = {
        "race_fit": {"n": int(len(clean)), "rmse_s": round(float(np.sqrt(np.mean(resid ** 2))), 4),
                     "r2": round(float(1 - np.var(resid) / np.var(y)), 4)},
        "quali_fit": {"n": int(len(q)), "rmse_s": round(float(np.sqrt(np.mean(q["_resid"] ** 2))), 4)},
        "deg_coef_s_per_lap": round(deg_coef, 5),
        "fuel_prior_s_per_lap": FUEL_PRIOR,
    }
    (PARAMS / "calibration_fit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"params ecrits dans {PARAMS}")


if __name__ == "__main__":
    main()
