import unittest

import numpy as np

from analyze import upper
from checkpoints import auc, top_quarter
from draw import SIZES, jobs
from pack import project
from tail_stats import metrics, paired_hit, parts


class Diagnostics(unittest.TestCase):
    def test_assignments(self):
        expected = {(i,a) for a,n in SIZES.items() for i in range(n)}
        self.assertEqual(len(expected), 2040)
        self.assertEqual(len(list(jobs())), len(expected))
        self.assertEqual(expected, set(jobs()))

    def test_translation(self):
        y = np.arange(81, 101)
        d = metrics(y+1, y)
        self.assertAlmostEqual(d["gap"], 0.)
        self.assertAlmostEqual(d["beyond_shift"], 0.)
        self.assertAlmostEqual(d["p90"], .05)
        self.assertAlmostEqual(d["top"], 1.)
        self.assertAlmostEqual(d["center"], 1.)
        self.assertAlmostEqual(parts(y)["bottom"], 81.5)

    def test_partial_shift(self):
        y = np.arange(84, 94)
        x = y.copy()
        x[1:5] += 1
        d = metrics(x, y)
        self.assertAlmostEqual(d["shift_gain"], .05)
        self.assertAlmostEqual(d["beyond_shift"], -.05)

    def test_shape(self):
        y = np.arange(80, 90)
        x = y.copy()
        x[-1] += 2
        d = metrics(x, y)
        self.assertAlmostEqual(d["gap"], 2.)
        self.assertAlmostEqual(d["beyond_shift"], .1)

    def test_pairing(self):
        p = paired_hit([1]*13+[0]*9+[1]*4, [0]*13+[1]*13)
        self.assertEqual((p["only_candidate"], p["only_reference"], p["both"]), (13,9,4))
        self.assertAlmostEqual(p["exact_p"], .5234670639)
        self.assertEqual(paired_hit([True],[True])["exact_p"], 1.)

    def test_ties(self):
        x = np.array([2, 2, 2, 3, 0, 1, 0, 1])
        np.testing.assert_allclose(top_quarter(x), [1/3,1/3,1/3,1,0,0,0,0])
        self.assertEqual(auc(np.ones(8), x > 2), .5)
        self.assertEqual(auc(x, x > 2), 1.)

    def test_projection(self):
        game = [dict(observation=dict(remaining=20))]*161
        end = dict(limit=175, status="finish", pieces=162, cleared=100)
        projected = project(game + [dict(observation=dict(remaining=1))], end)
        self.assertEqual(projected, dict(limit=161,status="limit",pieces=161,cleared=99))
        for status in ["no_move","topout","finish"]:
            self.assertEqual(project(game, dict(end,status=status,pieces=161))["status"], status)
        self.assertEqual(end["limit"], 175)
        self.assertAlmostEqual((1-upper(480,0))**480, .05)
        self.assertIsNone(upper(480,1))


if __name__ == "__main__":
    unittest.main()
