"""Tests des cartes de saison (f1sim.cards). Lancer : python tests/test_cards.py (ou pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from f1sim.cards import build_cards, indicator_notes, level_label  # noqa: E402


def test_notes_centre_and_bounds():
    notes = indicator_notes({"a": 1.0, "b": 2.0, "c": 3.0}, higher_better=True)
    assert notes["b"] == 10.0          # la moyenne vaut 10
    assert notes["c"] > notes["a"]      # plus haut = meilleur
    assert all(0 <= v <= 20 for v in notes.values())


def test_lower_is_better_inverts():
    notes = indicator_notes({"a": 1.0, "b": 2.0, "c": 3.0}, higher_better=False)
    assert notes["a"] > notes["c"]


def test_constant_values_give_middle_note():
    assert set(indicator_notes({"a": 5.0, "b": 5.0}, True).values()) == {10.0}


def test_level_thresholds():
    assert level_label(16) == "Élite"
    assert level_label(13) == "Très bon"
    assert level_label(10) == "Bon"
    assert level_label(7) == "Moyen"
    assert level_label(6.9) == "Fragile"


def _params():
    drivers = {
        "d1": {"pace_race_s": -0.5, "pace_quali_s": -0.4, "consistency_s": 0.7, "tyre_mgmt": 0.9,
               "overtake_skill": 1.0, "dnf_rate": 0.0},
        "d2": {"pace_race_s": 0.5, "pace_quali_s": 0.4, "consistency_s": 0.9, "tyre_mgmt": 1.1,
               "overtake_skill": -1.0, "dnf_rate": 0.2},
    }
    cars = {
        "c1": {"chassis_pace_s": 1.0, "engine_pace_s": 0.5, "quali_pace_s": 2.0, "dev_per_round_s": -0.01,
               "dnf_rate_mechanical": 0.05, "pit_crew_factor": 0.95, "strategy_skill": 0.5},
        "c2": {"chassis_pace_s": 2.0, "engine_pace_s": 0.5, "quali_pace_s": 3.0, "dev_per_round_s": 0.01,
               "dnf_rate_mechanical": 0.15, "pit_crew_factor": 1.05, "strategy_skill": -0.5},
    }
    sim = {"driver_points_mean": {"d1": 300.0, "d2": 100.0}, "champion_prob": {"d1": 0.6, "d2": 0.0},
           "constructor_points_mean": {"c1": 400.0, "c2": 150.0}}
    return drivers, cars, sim


def test_build_cards_shape_and_team_lookup():
    drivers, cars, sim = _params()
    out = build_cards(drivers, cars, sim, {}, {"d1": "red-bull"}, {"d1": "Driver One"})
    assert len(out["indicators"]["drivers"]) == 6
    assert len(out["indicators"]["constructors"]) == 6
    first = out["drivers"][0]
    assert first["id"] == "d1" and first["name"] == "Driver One" and first["team"] == "red-bull"
    assert first["sim"]["champion_prob"] == 0.6
    assert set(first["notes"]) == {i["key"] for i in out["indicators"]["drivers"]}
    assert out["constructors"][0]["id"] == "c1"  # meilleure écurie en tête
    assert 0 <= out["constructors"][0]["overall"] <= 20


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
