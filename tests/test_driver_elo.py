import os
import sys
import unittest
from dataclasses import replace

SCRIPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "scripts")
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from elo.driver_elo import DriverEloParams, DriverEloState, step_race
from elo.elo_math import compute_course_update
from elo.ranking import RaceEntry, rank_entries


def entry(d, pos, laps=50, reason=None):
    return RaceEntry(driver_id=d, constructor_id="t", position_raw=pos, laps=laps,
                     grid_position=None, reason_retired=reason)


RACE = [entry("a", "1"), entry("b", "2"), entry("c", "3"), entry("d", "DNF", 10, "Engine")]


class TestDriverElo(unittest.TestCase):
    def test_default_matches_historical_update(self):
        params = DriverEloParams()
        state = DriverEloState(ratings={"a": 1100.0, "b": 1000.0, "c": 950.0, "d": 1200.0})
        step = step_race(state, RACE, "2020-01-01", params)
        ref = {"a": 1100.0, "b": 1000.0, "c": 950.0}
        rows, _ = compute_course_update(rank_entries(RACE[:3]), ref, k=50, scale=600)
        self.assertNotIn("d", step.rows)
        for d in "abc":
            self.assertAlmostEqual(step.rows[d].elo_after, rows[d].elo_after)

    def test_full_weight_counts_dnf(self):
        params = DriverEloParams(mechanical_dnf_weight=1.0)
        step = step_race(DriverEloState(), RACE, "2020-01-01", params)
        self.assertLess(step.rows["d"].elo_delta, 0)

    def test_low_weight_dnf_moves_less(self):
        full = step_race(DriverEloState(), RACE, "2020-01-01", DriverEloParams(mechanical_dnf_weight=1.0))
        low = step_race(DriverEloState(), RACE, "2020-01-01", DriverEloParams(mechanical_dnf_weight=0.25))
        self.assertAlmostEqual(low.rows["d"].elo_delta, 0.25 * full.rows["d"].elo_delta)

    def test_absence_decay_and_return_boost(self):
        params = replace(DriverEloParams(), absence_min_days=240, absence_decay_per_year=0.5,
                         return_k_boost=2.0, return_k_races=2)
        state = DriverEloState(ratings={"a": 1400.0, "b": 1000.0})
        step_race(state, [entry("a", "1"), entry("b", "2")], "2018-01-01", params)
        r_a = state.ratings["a"]
        step = step_race(state, [entry("a", "1"), entry("b", "2")], "2020-01-01", params)
        self.assertLess(step.before["a"], r_a)
        self.assertIn("a", step.returning)
        self.assertAlmostEqual(step.k_by_driver["a"], 100.0)
        self.assertAlmostEqual(step.k_by_driver["b"], 100.0)
        step2 = step_race(state, [entry("a", "1"), entry("b", "2")], "2020-01-15", params)
        self.assertAlmostEqual(step2.k_by_driver["a"], 75.0)

    def test_retired_driver_stays_frozen(self):
        params = replace(DriverEloParams(), absence_min_days=240, absence_decay_per_year=0.5,
                         return_k_boost=2.0, return_k_races=2)
        state = DriverEloState(ratings={"a": 1400.0, "b": 1000.0})
        step_race(state, [entry("a", "1"), entry("b", "2")], "2018-01-01", params)
        r_a = state.ratings["a"]
        # « a » ne revient jamais : ses courses suivantes n'existent pas
        for day in ("2020-01-01", "2022-01-01"):
            step_race(state, [entry("b", "1"), entry("c", "2")], day, params)
        self.assertEqual(state.ratings["a"], r_a)


if __name__ == "__main__":
    unittest.main()
