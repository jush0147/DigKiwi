import unittest
from two import HERE, DATA, ex, suffixes, select, search, Checker, COLORS
from geometry import solve


class TwoTests(unittest.TestCase):
    def test_bags(self):
        for phase in range(7):
            o=dict(hold="S",current_and_next_five=("IIIIII"+COLORS[:phase])[-6:],
                   revealed=14+phase,bag_mask=128-(1<<phase))
            s=suffixes(o)
            self.assertEqual(len(set(s)),[42,30,20,12,6,2,7][phase])
            self.assertTrue(all(a!=b or phase==6 for a,b in s))

    def test_reveal_order(self):
        paths={"IT":["A","B"],"IJ":["A","C"],"ST":["A","C"],"SL":["D","C"]}
        tree=select(paths)
        self.assertEqual(len(tree),2)
        self.assertEqual(len({r[0] for r in tree.values()}),1)
        self.assertEqual(len(select({s:r[1:] for s,r in paths.items()},True)),3)

    def test_individual_worlds(self):
        games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
               if g["arm"]=="base"]
        checker=Checker()
        try:
            for g in games[:4]:
                t=next(t for t in g["turns"] if t["before"]["garbage"]==6)
                o=t["before"]
                s=suffixes(o)
                q=o["current_and_next_five"]
                limited=search(o,q,s,checker,limit=1)
                self.assertEqual(set(limited["lower"].values()),{6})
                batch=search(o,q,s,checker)
                for pair in (s[0],s[-1]):
                    # The legacy scalar search stops after the first geometric
                    # candidate for this check. No reachability pruning.
                    scalar=solve(o,lambda _,p:dict(route=[None]*len(p)),scenario=pair)
                    self.assertNotEqual(scalar.get("reason"),"node_limit")
                    self.assertEqual(batch["lower"][pair],scalar["lower"])
        finally:
            checker.close()

    def test_strict_examples(self):
        games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
               if g["arm"]=="base"]+ex.load(DATA/"base.jsonl.gz")
        by_seed={g["seed"]:g for g in games}
        checked=0
        for group in ("development","validation"):
            for r in ex.load(DATA/(group+".jsonl.gz")):
                if r["lo"]<=r.get("fhi",r["n"]):
                    continue
                ts=by_seed[r["seed"]]["turns"]
                i=r["prefix"]
                obs=ts[i]["before"]
                for s in suffixes(obs):
                    q=obs["current_and_next_five"]+s
                    for j,key in enumerate(("free","forced")):
                        o=dict(ts[i+j]["before"],current_and_next_five=q[j:j+6])
                        result=solve(o,lambda _,p:dict(route=[None]*len(p)),scenario=q[j+6:])
                        self.assertNotEqual(result.get("reason"),"node_limit")
                        self.assertEqual(result["lower"],r[key]["lower"][s])
                    checked+=1
        self.assertEqual(checked,49)

    def test_archived(self):
        for r in ex.load(DATA/"development.jsonl.gz"):
            tree=select(r["free"]["routes"])
            self.assertEqual(len(tree),r["lo"])
            self.assertLessEqual(r["lo"],r["hi"])
            self.assertTrue(all(len(v)==r["free"]["lower"][k] for k,v in tree.items()))
            if len(tree)<r["n"]:
                self.assertEqual(r["played"],r["baseline"])


if __name__=="__main__":
    unittest.main()
