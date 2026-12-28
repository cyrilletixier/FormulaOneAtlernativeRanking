"""Tests de la valeur probable pilote (f1sim.careers). Lancer : python tests/test_careers.py (ou pytest)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from f1sim import careers  # noqa: E402


def test_variance_split_recovers_persistent_talent():
    rng = np.random.default_rng(0)
    drivers, seasons, e, n = [], [], [], []
    for d in range(400):
        talent = rng.normal(0, 0.2)                 # talent persistant, sd 0.2
        for y in (2000, 2001, 2002):
            races = int(rng.integers(10, 25))
            drivers.append(f"d{d}")
            seasons.append(y)
            e.append(talent + rng.normal(0, 0.1))   # bruit de saison, sd 0.1
            n.append(races)
    tau2, s2 = careers._variance_split(drivers, seasons, np.array(e), np.array(n, float))
    assert abs(np.sqrt(tau2) - 0.2) < 0.03, np.sqrt(tau2)
    assert abs(np.sqrt(s2) - 0.1 * np.sqrt(17.5)) < 0.3, np.sqrt(s2)


def test_posterior_moves_towards_observed_with_more_races():
    curve = {"_tau2": 0.01, "_s2": 0.5}
    _, w_few = careers.posterior(1.0, 0.0, 2, curve)
    _, w_many = careers.posterior(1.0, 0.0, 40, curve)
    assert w_few < w_many
    assert careers.posterior(1.0, 0.0, 1000, curve)[0] > 0.95


def test_n_mode_gives_low_weight_to_one_race_driver():
    old = careers.MODE, careers.K_RACES
    try:
        careers.MODE, careers.K_RACES = "n", 5.0
        val, w = careers.posterior(3.0, 0.0, 1, {"_tau2": 1.0, "_s2": 0.0})
        assert w < 0.2 and val < 0.6          # une seule course : valeur tirée vers le prior
        _, w24 = careers.posterior(3.0, 0.0, 24, {"_tau2": 1.0, "_s2": 0.0})
        assert w24 > 0.8
    finally:
        careers.MODE, careers.K_RACES = old


def test_fit_curve_recovers_age_effect():
    rng = np.random.default_rng(1)
    rows = []
    for i in range(300):
        age = float(rng.uniform(19, 40))
        gp = float(rng.uniform(0, 300))
        y = 0.1 * (age - 27) / 10 + rng.normal(0, 0.05)
        rows.append({"driver": f"d{i}", "season": 2000 + i % 10, "n": 15, "age": age, "gp_before": gp,
                     "pace_race_s": y, "pace_quali_s": None, "consistency_s": None,
                     "tyre_mgmt": None, "overtake_skill": None, "dnf_rate": None})
    curves = careers.fit_curves(rows)
    assert "pace_race_s" in curves and "pace_quali_s" not in curves
    slope = curves["pace_race_s"]["coef"]["age-27"]
    assert abs(slope - 0.01) < 0.003, slope


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
