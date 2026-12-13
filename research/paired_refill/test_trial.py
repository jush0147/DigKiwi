import unittest
from assess import DATA,gzip,json,per_source,stream


class TestTrial(unittest.TestCase):
    def setUp(self):
        with gzip.open(DATA/'batch0.jsonl.gz') as f:
            self.g=json.loads(next(f))

    def test_independent_selection(self):
        decision=per_source(self.g)['choose']
        self.g['arms'][8:]=self.g['arms'][:8]
        self.assertEqual(per_source(self.g)['choose'],decision)

    def test_bag_tamper(self):
        self.g['arms'][0]['finite'][2]['before']['bag_mask']^=1
        with self.assertRaises(AssertionError):
            per_source(self.g)

    def test_cross_world_pairing(self):
        self.g['arms'][1],self.g['arms'][3]=self.g['arms'][3],self.g['arms'][1]
        with self.assertRaises(AssertionError):
            per_source(self.g)

    def test_new_holes(self):
        sequences=[]
        for r in self.g['arms'][::2]:
            _,h,_=stream(r,0)
            sequences.append(tuple(h[i] for i in range(9,19)))
        self.assertEqual(len(set(sequences)),8)


if __name__=='__main__':
    unittest.main()
