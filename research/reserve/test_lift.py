import itertools
import json
from hashlib import sha256
from pathlib import Path
import unittest
from kernel import exact
from lift import anchors,ROW,slices,costs,row_cost
from lift_eval import HERE,lemma,shape,MINOS


class Lift(unittest.TestCase):
    def test_draw(self):
        a=HERE/'lift/draw.json'
        self.assertEqual(sha256(a.read_bytes()).hexdigest(),
                         '992eaa777682873e1e6d7c2115df90c0898c537f4b3fb108169201ad17452e14')
        d=json.loads(a.read_bytes())
        old=json.loads((HERE/'results/draw.json').read_bytes())
        self.assertEqual(len(set(d['seeds'])),48)
        self.assertTrue(set(d['seeds']).isdisjoint(old['seeds']))
        self.assertEqual(d['binaries'],old['binaries'])

    def test_all_anchors(self):
        # Exhaust the relaxed assignments for two initial 3-cell rows,
        # three anchors, followed by three empty rows.
        for cap in itertools.product(range(8),repeat=2):
            for xs in itertools.product(range(3),repeat=3):
                valid=[]
                for ys in itertools.combinations_with_replacement(range(5),3):
                    if len(set(zip(ys,xs)))!=3:
                        continue
                    if all(y>=2 or not cap[y]>>x&1 for x,y in zip(xs,ys)):
                        valid.append(ys)
                self.assertEqual(anchors(cap,xs),tuple(map(min,zip(*valid))))

    def test_all_slices(self):
        self.assertEqual(lemma(),116)
        # Replace one legal dig slice and one arbitrary prep slice.
        # The bound must remain below the known one-piece completion.
        for p in MINOS:
            for r in range(4):
                c=shape(p,r)
                for x in range(10-max(j for i,j in c)):
                    prep={sum(1<<(j+x) for i,j in c if i==y) for y in range(max(i for i,j in c)+1)}
                    for a,u in itertools.product(range(10),[True,False]):
                        for m in prep:
                            for s in slices(a,u):
                                if not m&s:
                                    k,b=row_cost(m|s,((a,u),))
                                    self.assertLessEqual(k,1)
                                    self.assertLessEqual(b,int(p!='O'))

    def test_parity(self):
        self.assertEqual(costs([ROW^sum(1<<x for x in (2,4,5,8))],[1]),[(1,1,3,2)])
        self.assertEqual(costs([],[3,4,3])[-1][0],1)
        self.assertEqual(costs([0],[3,4,3])[-1][1],1)
        self.assertEqual(costs([0],[3,4,5,6,3])[-1][1],0)

    def test_kernel(self):
        # Independent labelled enumeration, before lumping by edge type.
        n=5
        w=[1]+[2]*8+[1]
        mass=[0]*3
        prep=[0]*3
        for xs in itertools.product(range(10),repeat=n):
            if any(i==j for i,j in zip(xs,xs[1:])):
                continue
            v=w[xs[0]]
            for i,j in zip(xs,xs[1:]):
                v*=w[j]*(272//(18-w[i]))
            z=anchors([],xs)
            mass[z[-1]]+=v
            prep[max((10*f-3*i+3)//4 for i,f in enumerate(z))]+=v
        r=exact(n)[n]
        self.assertEqual(mass,list(map(int,r['floor_mass'])))
        self.assertEqual(prep,list(map(int,r['prep_mass'])))


if __name__=='__main__':
    unittest.main()
