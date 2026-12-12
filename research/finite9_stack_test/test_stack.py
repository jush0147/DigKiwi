import unittest
from copy import deepcopy

from analyze_stack import PREVIOUS, advance, entrance, ex, group, work
from stack_test import SEEDS, CASES, VALID, LAST, audit_joint, WEIGHTS, json


class CapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = [g for g in ex.load(PREVIOUS/"valid.jsonl.gz") if g["task"]=="cap9"]

    def test_new_seeds(self):
        self.assertEqual(len(set(SEEDS)),120)
        self.assertFalse(set(SEEDS)&{s for t,s in CASES+VALID+LAST})

    def test_mass_balance(self):
        for g in self.old:
            obs = g["turns"][0]["before"]
            e = entrance(obs)
            self.assertIsNotNone(work(g,e["cells"]))
            with self.assertRaises(AssertionError):
                work(g,e["cells"]+1)

    def test_phase(self):
        obs = deepcopy(self.old[0]["turns"][0]["before"])
        obs["revealed"]+=1
        with self.assertRaises(AssertionError):
            entrance(obs)

    def test_gate(self):
        for upper,tail,target in [(0,4,False),(-0.1,3,False),(-0.1,4,True)]:
            self.assertEqual(advance({"interval_95":[-1,upper]},
                                     {"left":{13:4}},{"left":{13:tail}}),target)

    def test_live_scores(self):
        weights = json.loads(WEIGHTS.read_text())
        count = 0
        for g in ex.load(PREVIOUS/"parity.jsonl.gz"):
            if g["task"]!="cap9" or g["arm"]!="expanded":
                continue
            ref = next(x for x in self.old if x["seed"]==g["seed"] and x["arm"]=="base")
            j,d = audit_joint(ref,g,weights)
            count+=1
            d["take"] = not d["take"]
            with self.assertRaises(AssertionError):
                audit_joint(ref,g,weights)
        self.assertGreater(count,0)

    def test_coverage(self):
        self.assertEqual(group([dict(take=False,delta=0),dict(take=False,lock=2,delta=0),
                                dict(take=True,lock=1,delta=-2),dict(take=True,lock=3,delta=1)]),
                         dict(n=4,offered=3,accepted=2,total=-1,wins=1,losses=1))


if __name__=="__main__":
    unittest.main()
