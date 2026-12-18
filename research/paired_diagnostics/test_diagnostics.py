"""No new random seeds or games are drawn by these tests."""
from itertools import permutations
import json
import unittest

import numpy as np

from budget import exchange
from checkpoint import rank
from forks import paired_change
from collect import selected
from corpus import check_fresh, flux_blocks, neon_seeds, records, SOURCE, valid_ids
from diagnose import load, overlap


class TestEvidence(unittest.TestCase):
    def test_counts_against_archive(self):
        raw = records()
        self.assertEqual(len(raw), 20000)
        data = json.loads((SOURCE/"results/summary.json").read_bytes())
        for arm, expected in data["per_strategy"].items():
            rows = [r for r in raw if r["strategy"]==arm]
            complete = [r["pieces"] for r in rows if r["status"]=="finish"]
            self.assertEqual(round(sum(complete)/len(complete),4), expected["pieces"]["mean"])
            for t in (161,165,170,175,180):
                self.assertEqual(sum(x<=t for x in complete),expected["tails"][f"le_{t}"]["count"])
        self.assertEqual(len(selected()),148)

    def test_reuse_rejected(self):
        for example in [neon_seeds()[0], str(neon_seeds()[-1]), next(flux_blocks())[0]]:
            with self.assertRaises(ValueError):
                check_fresh([example])
        for bad in [[],[1,"1"],["2","02"],[2**64],[-1],[False],[2.5],["1.0"]]:
            with self.assertRaises(ValueError):
                valid_ids(bad)

    def test_overlap_null(self):
        toy = np.eye(4, dtype=bool)
        p = overlap(toy)
        self.assertAlmostEqual(p["p_no_overlap"],24/4**4)
        toy[:,1:] = False
        self.assertAlmostEqual(overlap(toy)["p_no_overlap"],1)
        scores = load()[0]
        for t in (170,175):
            cases = overlap(scores<=t)
            prob, n = 1., 5000
            for count in cases["hits"]:
                for k in range(count):
                    prob *= (n-k)/(5000-k)
                n -= count
            self.assertAlmostEqual(cases["p_no_overlap"],prob)

    def test_equal_progress_excludes_same_seed(self):
        y = np.array([True, True, False, False])
        r = rank(y, np.array(["a","b","b","c"]), np.array([60,59,59,60]),
                 np.array([0,1,1,0]))
        self.assertEqual((r["comparisons"],r["equal_digs"]),(3,1))
        self.assertEqual(r["exchange_auc_equal_digs"],.5)

    def test_clustered_change(self):
        # First two prefixes came from one opening and must move together.
        weights = np.array([[2,2,0],[0,0,2],[1,1,1]])
        result = paired_change(np.array([True,False,True]),np.array([False,True,False]),weights)
        self.assertAlmostEqual(result["difference"],1/3)
        self.assertNotIn("exact_p",result)
        self.assertAlmostEqual(result["cluster_ci95"][0],.05/3)

    def test_pairs(self):
        first = np.array([True,False,True,False])
        second = np.array([True,False,False,False])
        drop = np.array([True,True,False,True])
        pairs = exchange(first,second,drop)
        avg = np.mean([second[j] if drop[i] else first[i] for i,j in permutations(range(4),2)])
        self.assertAlmostEqual(avg,pairs["rate"])
        self.assertEqual((pairs["pairs"],pairs["swaps"],pairs["lost"],pairs["rescued"]),(2,1,1,0))
        self.assertEqual(exchange(first,second,~np.ones(4,dtype=bool))["rate"],first.mean())
