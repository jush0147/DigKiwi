import unittest
import copy
import json
import numpy as np
from train import target, fit, features, DATA


class Agreement(unittest.TestCase):
    def test_conservative_target(self):
        self.assertEqual(target((-2,-0.25)),-0.25)
        self.assertEqual(target((5,3)),2)
        for pair in [(-1,1),(1,0),(0,0),(0,-1)]:
            self.assertIsNone(target(pair))

    def test_swap_is_antisymmetric_and_zero_column_safe(self):
        x=np.array([[1.,0.,1.],[2.,0.,1.],[-1.,0.,2.]])
        y=np.array([1.,1.,-0.5])
        w=fit(x,y)
        np.testing.assert_allclose(w,fit(-x,-y))
        np.testing.assert_allclose(x@w,-((-x)@w))
        self.assertEqual(w[1],0.)

    def test_public_only_replay_and_swap(self):
        data=json.loads((DATA/'train.json').read_text())
        rows=[r for r in data if r['split']][:3]
        pairs=[copy.deepcopy(r['pair']) for r in rows]
        for p in pairs:
            p['moves'].reverse()
            p['obs']['spawned']+=20
            p['obs']['revealed']+=14
        for r,b in zip(rows,features(pairs),strict=True):
            self.assertEqual(r['features'],b[::-1])

    def test_distinct_sources(self):
        data=json.loads((DATA/'train.json').read_text())
        self.assertEqual(len({r['seed'] for r in data}),len(data))
        self.assertTrue(all(r['seed']<14917001001 for r in data))


if __name__=='__main__':
    unittest.main()
