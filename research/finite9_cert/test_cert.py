import unittest
from geometry import DIG, PREP, FULL, placements, solve, sources
from counterexample import SHAPES


class CertificateTests(unittest.TestCase):
    def test_all_orientations_against_rules(self):
        for piece, poses in SHAPES.items():
            self.assertEqual(set(PREP[piece]),
                             {tuple(sorted((x,y) for y,x in s)) for s in poses})
            expected=set()
            for s in poses:
                low=[x for y,x in s if y==0]
                if len(low)==1:
                    expected.add(tuple(sorted((x-low[0],y) for y,x in s)))
            self.assertEqual(set(DIG[piece]),expected)
        self.assertEqual(max(map(len,DIG.values())),3)
        self.assertFalse(DIG["O"])

    def test_simultaneous_clear(self):
        self.assertEqual(list(placements((FULL^1,),"I",0,True)),[(1,1)])
        self.assertEqual(list(placements((1,),"I",0,True)),[])

    def test_empty_hold_and_same_color(self):
        self.assertEqual(list(sources("IIJ",None)),
                         [(False,"I","IJ",None),(True,"I","J","I")])
        self.assertEqual(list(sources("TI","O"))[1],(True,"O","I","T"))

    def test_no_false_unsat_from_limits(self):
        o=dict(board_bottom_up=[".GGGGGGGGG"],garbage=1,deadline=" "*10,
               current_and_next_five="IOTSLJ",hold=None)
        blocked=lambda o,p:dict(blocked=0)
        limited=solve(o,blocked,limit=1)
        self.assertEqual(limited["reason"],"node_limit")
        failed=solve(o,blocked)
        self.assertEqual(failed["status"],"UNKNOWN")
        self.assertEqual(failed["lower"],1)
        self.assertEqual(failed["excluded"],[])

    def test_guard_unknown_piece(self):
        o=dict(board_bottom_up=[".GGGGGGGGG","G.GGGGGGGG"]*3,garbage=6,
               deadline=" "*10,current_and_next_five="IOTSLJ",hold=None)
        self.assertEqual(solve(o,None)["reason"],"preview")


if __name__=="__main__":
    unittest.main()
