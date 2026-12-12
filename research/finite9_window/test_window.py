import unittest
from window import DATA, ex, tails, prefix, solve
from window_stats import probability


class WindowTests(unittest.TestCase):
    def test_bag(self):
        o=dict(revealed=13,current_and_next_five="IOTSZJ",bag_mask=64)
        self.assertEqual(tails(o),"L")
        self.assertEqual(tails(dict(o,revealed=14,bag_mask=127)),"IOTSZJL")
        with self.assertRaises(AssertionError):
            tails(dict(o,bag_mask=1))

    def test_empty_hold(self):
        a=[["Hold","Left","HD"]]
        b=[["Hold","Right","HD"]]
        self.assertEqual(prefix(a,True),prefix(b,True))
        self.assertNotEqual(prefix(a,False),prefix(b,False))
        self.assertNotEqual(prefix(a,True),prefix([["HD"]],True))
        c=dict(possible=2,worlds={p:dict(status="MATCH",route=r)
                                   for p,r in zip("IT",[a,b])})
        self.assertEqual(probability(c,True),(2,2,2))
        self.assertEqual(probability(c,False),(1,2,2))

    def test_guard_empty_budget(self):
        o=dict(board_bottom_up=[".GGGGGGGGG","G.GGGGGGGG"]*3+[".GGGGGGGGG"],
               garbage=7,deadline=" "*10,current_and_next_five="IOTSLJ",hold=None)
        self.assertEqual(solve(o,None,scenario="Z")["reason"],"preview")

    def test_forced_move(self):
        row=next(r for r in ex.load(DATA/"forced.jsonl.gz") if r["seed"]==13462831003)
        self.assertEqual((row["lo"],row["hi"],row["fhi"],row["n"]),(4,5,0,6))
        self.assertTrue(all(w["lower"]==7 for w in row["worlds"].values()))

    def test_branch_coverage(self):
        for file in ("window","validation"):
            for r in ex.load(DATA/(file+".jsonl.gz")):
                for c in r["checks"]:
                    if "branches" in c:
                        self.assertEqual(c["branches"].keys(),c["worlds"].keys())
                        self.assertEqual({len(v) for v in c["branches"].values()},{7})
                        self.assertEqual(probability(c,False),(len(c["worlds"]),)*3)


if __name__=="__main__":
    unittest.main()
