import unittest
import numpy as np

from draw import jobs, SIZES
from sessions import play, measure, Clock
from exchange import consider
from order import chances, rate

LOW=dict(prior=.1,intercept=-100,coef=[0]*15)
HIGH=dict(LOW,intercept=100)


def state(t):
    return dict(locked=t,remaining=100-t//2,garbage_rows=3,hold="I",
                rows=[1022,1021,1022]+[0]*17,current="J",next=list("LTSZO"))


def game(i,win=False,digs=84,n=161,proof=None,unsafe=None):
    data=[]
    for t in range(n):
        m=(1000,t==proof,False,t//2,4,4,0,6 if t==unsafe else 0,20,False)
        data.append((state(t),m))
    status="finish" if win else "limit"
    return data, dict(i=i,status="limit" if n>161 else status,status175=status,digs=digs)


class Exchange(unittest.TestCase):
    def test_one_check(self):
        self.assertIsNone(consider(state(79),106500,10000,161,LOW))
        self.assertIsNone(consider(state(110),107001,10000,161,LOW))
        self.assertFalse(consider(state(110),105999,10000,161,LOW))
        self.assertTrue(consider(state(110),106001,10000,161,LOW))
        self.assertFalse(consider(state(110),106001,10000,161,HIGH))
        self.assertTrue(consider(state(99),115999,10000,175,LOW))
        self.assertIsNone(consider(state(121),106001,10000,161,LOW))

    def test_exchange_cost_and_possible_lost_hit(self):
        pair=[game(0,True),game(1)]
        a=play(pair,"finish161",False)
        b=play(pair,"finish161",True,model=LOW)
        self.assertEqual(a[0]["hit"],1)
        self.assertEqual(b[0]["reason"],"exchange")
        self.assertEqual(b[1]["before"],b[0]["after"])
        self.assertEqual(measure([(a,b)])["abandoned_first_hits"],1)
        self.assertEqual(b[1]["check_at"],-1)
        self.assertEqual(play(pair,"finish161",True,model=HIGH)[0]["hit"],1)

    def test_no_lookahead(self):
        t=play([game(0),game(1,True)],"progress90",True,model=LOW)[0]
        u=play([game(0,True,digs=90),game(1)],"progress90",True,model=LOW)[0]
        self.assertEqual(t,u)

    def test_proof_and_abort(self):
        p=[game(0,digs=91,proof=50),game(1,True)]
        self.assertEqual([t["reason"] for t in play(p,"finish161",True)],["gate","finish"])
        self.assertEqual(play(p,"progress90",False)[0]["hit"],1)
        a=play([game(0,unsafe=5),game(1,True)],"finish161",True)
        self.assertEqual(len(a),1)
        self.assertEqual(a[0]["reason"],"abort")

    def test_late_finish(self):
        pair=[game(0,True,n=168),game(1)]
        self.assertFalse(play(pair,"finish161",False)[0]["hit"])
        self.assertTrue(play(pair,"finish175",False)[0]["hit"])

    def test_all_distinct_pairs(self):
        games=[game(0,digs=94),game(1),game(2,unsafe=4),game(3,digs=90)]
        for task in ("finish161","progress90"):
            for use in (False,True):
                def first(g,swap):
                    return play([g],task,swap,model=LOW,first_only=True)[0]
                a=[first(g,use) for g in games]
                b=[first(g,False) for g in games]
                m=chances(a,b)
                s=0
                for i,g in enumerate(games):
                    for j,h in enumerate(games):
                        if i!=j:
                            expected=any(t["hit"] for t in play([g,h],task,use,model=LOW))
                            self.assertEqual(m[i,j],expected)
                            s+=expected
                self.assertAlmostEqual(rate(m),s/12)
                self.assertFalse(np.diag(m).any())

    def test_assignment(self):
        self.assertEqual(len(list(jobs())),810)
        self.assertEqual(set(jobs()),{(i,a) for a,n in SIZES.items() for i in range(n)})


if __name__=="__main__":
    unittest.main()
