"""Independent checks on the reductions and on the finite proof tables."""
import csv
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import unittest

from antichain import costs
from construct import DIGS
from deletion import evaluate
from replay import supply

HERE = Path(__file__).resolve().parent
DATA = HERE/"evidence"


class Study(unittest.TestCase):
    def test_prefix_supply(self):
        for d in range(1, 1001):
            n = supply(d)

            def upper(t):
                return min(t, t+1-(t+1)//7)

            self.assertLess(upper(n-1), d)
            self.assertGreaterEqual(upper(n), d)
            self.assertEqual((4*n-d)%10 == 0, d%30 in (10,24,26))

    def test_potential(self):
        # Check the certificate locally, without calling the min-plus iteration.
        p = {}
        with (DATA/"potentials.tsv").open() as f:
            for row in list(csv.reader(f, delimiter="\t"))[1:]:
                h,a,b,c,v = map(int,row)
                p[h,(a,b,c)] = v
        self.assertEqual(len(p), 53)
        self.assertEqual(max(v for (h,s),v in p.items() if h==0),14)
        for (last, s), v in [*p.items(), ((0,(0,0,0)),0), ((1,(0,0,0)),0)]:
            for keep in product([False,True], repeat=3):
                residue = [r for r,k in zip(s,keep) if k] + [0]*3
                charge = sum(10-r.bit_count() for r,k in zip(s,keep) if not k)
                for _,_,x,h,low,high in DIGS:
                    if h != 1-last:
                        continue
                    t = residue[:3]
                    old = sum(r.bit_count() for r in t)
                    for j,(lo,hi) in enumerate(zip(low,high)):
                        for y in range(lo,hi):
                            t[y] |= 1<<(x+j)
                    if sum(r.bit_count() for r in t) == old+3:
                        self.assertGreaterEqual(p[h,tuple(t)], v+7-charge)

    def test_antichain(self):
        rng = random.Random(416)
        for _ in range(24):
            word = [rng.randrange(10)]
            for _ in range(5):
                word.append((word[-1]+rng.randrange(1,10))%10)
            truth = min(evaluate(word).values())
            self.assertEqual(list(costs(word,True))[-1][0], truth)
            self.assertEqual(list(costs(word,False))[-1][0], truth)

    def test_periods(self):
        with (DATA/"periods.csv").open() as f:
            records = list(csv.DictReader(f))
        self.assertEqual(len(records),90)
        for row in records:
            word = [int(row["a"]),int(row["b"])]*50
            self.assertEqual(list(costs(word,True))[-1][0], int(row["F100"]))

    def test_regenerate_join(self):
        with (DATA/"best100.jsonl").open() as f:
            spec = json.loads(next(f))
        with (DATA/"openings.tsv").open() as f:
            openings = list(csv.DictReader(f,delimiter="\t"))
        # Two different witnesses, including one with O first in bag 2.
        row = openings[0]
        src = row["bag"]+"OISZJTL"+"".join(spec["bags"][2:])
        holes = row["six_holes"]+"967613"+spec["holes"][12:]
        text = "".join(spec["bags"])+" "+spec["holes"]+"\n"+src+" "+holes+"\n"
        proc = subprocess.run([HERE/"target/sample","--witness"],check=True,
                              text=True,input=text,capture_output=True)
        self.assertEqual([line.split()[:2] for line in proc.stdout.splitlines()],
                         [["100","0"],["100","0"]])


if __name__ == "__main__":
    unittest.main()
