"""Regression check against both archived online policies and the Rust parity traces."""
import json
import unittest
from copy import deepcopy

from analyze_replica import PREVIOUS, compare, event, ex, pairs, paired_report
from collect_replica import CASES


class ReplicaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ex.load(PREVIOUS/"valid.jsonl.gz")
        cls.old = json.loads((PREVIOUS/"heldout.json").read_text())

    def test_distinct_sources(self):
        previous = {g["seed"] for g in self.rows}
        self.assertTrue(previous.isdisjoint(s for _,s in CASES))

    def test_reproduce_previous(self):
        points = [(i,r) for i,(x,y) in enumerate(pairs(self.rows)) if (r:=event(x,y))]
        result = compare(self.rows,points)
        for arm in ("always","small","expanded"):
            ref = self.old["model" if arm=="small" else arm]
            self.assertEqual(result[arm]["accepted"],ref["accepted"])
            self.assertEqual(result[arm]["avg"],ref["avg"])
            self.assertEqual(result[arm]["paired"]["mean"],ref["paired"]["mean"])
        for game in ex.load(PREVIOUS/"parity.jsonl.gz"):
            r = next(r for _,r in points if r["seed"]==game["seed"])
            d = game["turns"][r["lock"]-1]["placement"]
            score = r["small" if game["arm"]=="model" else "expanded"]
            self.assertAlmostEqual(score,d["prediction"])
            self.assertEqual(score<0,d["take"])

    def test_reject_hidden_source_mismatch(self):
        with self.assertRaises(AssertionError):
            paired_report(self.rows[::2],self.rows[1::2][::-1])

    def test_reject_different_observation(self):
        x,y = deepcopy(self.rows[:2])
        y["turns"][0]["before"]["bag_mask"] ^= 1
        with self.assertRaises(AssertionError):
            event(x,y)


if __name__=="__main__":
    unittest.main()
