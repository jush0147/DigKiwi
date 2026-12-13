import unittest
from evaluate import decisions, evaluate, collect, np, audit, DATA, gzip, json


class TestPrecision(unittest.TestCase):
    def test_all_subsets(self):
        x=np.full((1,16,2),15)
        x[:,0,1]=14
        a,b,q=decisions(x)
        self.assertEqual((bool(a[0]),bool(b[0]),q[0]),(True,True,.25))
        x[:,0,1]=15
        self.assertFalse(any(v[0] for v in decisions(x)))

    def test_selection_independent(self):
        c=np.full((1,20,2),15)
        c[:,:4,1]=14
        c[:,4:16,1]=16
        c[:,16:,1]=10
        v=evaluate(c)
        self.assertEqual(v['selected'],[1,0])
        self.assertEqual(v['primary'][0],5)
        c[:,16:,1]=17
        w=evaluate(c)
        self.assertEqual(w['selected'],v['selected'])
        self.assertEqual(w['primary'][0],-2)

    def test_tampering(self):
        with gzip.open(DATA/'batch0.jsonl.gz') as f:
            g=json.loads(next(f))
        r=g['arms'][0]
        r['finite'][1]['before']['bag_mask']^=1
        with self.assertRaises(AssertionError):
            audit(r,0,{})


if __name__=='__main__':
    unittest.main()
