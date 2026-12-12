import json
import unittest
from collections import Counter
from copy import deepcopy
from itertools import combinations

from frozen import PREVIOUS, WEIGHTS, audit_joint, ex
from results import gate, hindsight
from selection import matched_choice, subset_totals


class FrozenTests(unittest.TestCase):
    def test_subset_counts(self):
        values = [2,0,-1,-1,3,-2]
        for k in range(len(values)+1):
            self.assertEqual(subset_totals(values,k),
                             Counter(map(sum,combinations(values,k))))

    def test_fixed_strata(self):
        events = [dict(task=t, delta=d, take=a) for t,d,a in
                  [("fresh9",-2,True),("fresh9",0,False),
                   ("cap9",2,True),("cap9",1,False)]]
        ref = matched_choice(events)
        self.assertEqual(ref["subsets"],4)
        self.assertEqual(ref["fraction_as_good"],0.5)

    def test_empty_choice(self):
        self.assertEqual(matched_choice([])["totals"],{0:1})

    def test_retrospective_bound(self):
        def games(*costs):
            return [dict(finish="finished",turns=[None]*n) for n in costs]
        res = hindsight(games(15,13,16),games(12,15,14),games(15,15,14))
        self.assertEqual(res["maximum_total_saving"],5)
        self.assertEqual(res["accepted_losses"],2)
        self.assertEqual(res["missed_savings"],3)
        self.assertEqual(res["tail"][14],dict(possible=2,obtained=1,lost=1))

    def test_threshold(self):
        for upper,count,want in ((0,6,False),(-0.01,4,False),(-0.01,5,True)):
            self.assertEqual(gate({"ci":[-1,upper]},{"left":{13:5}},
                                  {"left":{13:count}}),want)

    def test_previous_live_rust_predictions(self):
        w = json.loads(WEIGHTS.read_text())
        baselines = {g["seed"]:g for g in ex.load(PREVIOUS/"valid.jsonl.gz")[::2]}
        for g in ex.load(PREVIOUS/"parity.jsonl.gz"):
            if g["arm"]!="expanded":
                continue
            b = baselines[g["seed"]]
            j,_ = audit_joint(b,g,w)
            invalid = deepcopy(g)
            invalid["turns"][j-1]["placement"]["prediction"] += 0.5
            with self.assertRaises(AssertionError):
                audit_joint(b,invalid,w)


if __name__=="__main__":
    unittest.main()
