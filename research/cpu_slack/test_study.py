"""Small deterministic checks. Run from research/cpu_slack with python -m unittest."""
import unittest

from clock_model import Clock, session
from gate import impossible, successors, ROW, low


def observation():
    return dict(current="I", hold="O", next=list("TSZJL"), rows=[ROW ^ 1]+[0]*19,
                remaining=1, locked=160, garbage_rows=1)


def game(i, outcome="limit", proof=None, hard=None, guard=None):
    return dict(i=i, status=outcome, moves=[
        (10, t == proof, t == hard, t//2, 5, 5, 6 if guard == t else 0, 0, 0, False)
        for t in range(161)])


class Proof(unittest.TestCase):
    def test_one_lock(self):
        self.assertFalse(impossible(observation(), 1))
        # A covered single hole cannot be entered in the last lock.
        o = dict(observation(), rows=[ROW ^ 1, 1]+[0]*18)
        self.assertTrue(impossible(o, 1))
        self.assertFalse(impossible(dict(o, rows=[ROW ^ 2]+[0]*19), 1))

    def test_limits(self):
        self.assertFalse(impossible(observation(), 1, budget=0))
        self.assertTrue(impossible(observation(), 0))
        self.assertFalse(low(dict(observation(), rows=[ROW ^ 1]+[0]*7+[2]+[0]*11)))
        self.assertFalse(any(d for d, _ in successors(0, 4, "O", True)))

    def test_hold(self):
        # Hold is separate. Only the held I can dig.
        o = dict(observation(), hold="I", current="O")
        self.assertFalse(impossible(o, 1))
        self.assertTrue(impossible(o, 1, force=dict(inputs=["HD"], piece="O", row=1,
                                                   column=4, rotation=0)))


class Time(unittest.TestCase):
    def test_overlap(self):
        m = game(0)["moves"][0]
        c = Clock()
        self.assertEqual(c.slot(5), c.price(m, True))
        self.assertAlmostEqual(c.slot(5)+215, c.price((200000, *m[1:]), True))

    def test_abort_is_terminal(self):
        g = game(0, guard=1)
        r = session([g, game(1, "finish")], "gate", Clock(glide=False))
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["reason"], r[0]["played"]), ("abort", 1))
        self.assertEqual(session([g], "play")[0]["reason"], "limit")

    def test_start_budget(self):
        games = [game(0, proof=100, hard=140), game(1, "finish"), game(2)]
        short = session(games, "bound")
        proof = session(games, "gate")
        self.assertEqual([x["reason"] for x in short], ["bound", "time"])
        self.assertEqual([x["reason"] for x in proof], ["gate", "finish"])
        self.assertEqual(len(session(games, "gate", Clock(cap=1))), 1)
        self.assertFalse(session(games, "gate", Clock(seconds=30)))


if __name__ == "__main__":
    unittest.main()
