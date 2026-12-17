"""Checks for time accounting and weighting. No study data required."""
import math
import unittest

from report import model_session, upper95
from run import ORIGINAL, check_draw, environment
from session import LIMIT, SETUP, SLOT, duration, replay, stop


def path(at):
    """Artificial public progress history. Used only for clock tests."""
    return [dict(turn=t, remaining=100-sum(k<=t for k in at),
                 non_o_upper=LIMIT-t, wall_us=1, inputs=1)
            for t in range(at[-1])] + [dict(status="finish")]


class BudgetTests(unittest.TestCase):
    def test_distinguish_legacy_and_corrected_studies(self):
        check_draw(dict(commit=ORIGINAL))
        current = dict(commit="1"*40, kind="bounded-random-v2",
                       source="reject", environment=environment())
        check_draw(current)
        for bad in (dict(current, commit=ORIGINAL), dict(current, source="uniform"),
                    dict(current, kind="neon-regression-v1"), dict(current, environment={})):
            with self.assertRaises(ValueError):
                check_draw(bad)
        current["environment"]["support/test/srs-shape-table.json"] = "old"
        with self.assertRaises(ValueError):
            check_draw(current)

    def test_equality_is_not_a_failure(self):
        self.assertIsNone(stop("bound", 140, 80, 20, SLOT, True))
        self.assertEqual(stop("bound", 140, 80, 19, SLOT, True), "bound")
        self.assertEqual(stop("bound", 140, 80, 20, SLOT-1, True), "time")
        self.assertEqual(stop("play", 140, 80, 19, SLOT, True), None)

    def test_no_extra_turns_or_free_starts(self):
        self.assertEqual(duration(dict(inputs=1, wall_us=5000)), SLOT)
        self.assertEqual(duration(dict(inputs=5, wall_us=230000)), 295000)
        g = path(list(range(61,161)))
        self.assertEqual(replay([g, g], 43, 2, "bound"), ([160*SLOT], ["finish"], 0))
        g[50]["wall_us"] = SLOT
        self.assertEqual(replay([g, g], 43, 2, "bound"), ([160*SLOT], ["time"], SLOT-45000))
        self.assertEqual(replay([g, g], 27, 2, "play"), ([], [], 27000000))

    def test_weighted_wins_follow_the_same_gate_as_real_games(self):
        # Include both an early lead and an extreme comeback.
        at1 = list(range(1,100)) + [161]
        at2 = list(range(62,162))
        weights = [dict(mass=0.001, dig_at=at1), dict(mass=0.003, dig_at=at2)]
        paths = [path(w["dig_at"]) for w in weights]
        for rule in ("play", "bound", "reserve"):
            for cap in (1,2):
                for slots in range(160,337):
                    left = slots*SLOT
                    budget = (left+SETUP)/1e6
                    statuses = [replay([g], budget, cap, rule, ideal=True)[1] for g in paths]
                    want = sum(w["mass"] for e,w in zip(statuses,weights) if e == ["finish"])
                    self.assertAlmostEqual(model_session(weights, [left], cap, rule), want)

    def test_censored_binomial_upper(self):
        self.assertAlmostEqual(upper95(0,60), 1-math.exp(math.log(.05)/60))
        self.assertAlmostEqual(upper95(59,60)**60, .95)
        self.assertEqual(upper95(60,60), 1.)


if __name__ == "__main__":
    unittest.main()
