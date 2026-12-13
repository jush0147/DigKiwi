import copy
import gzip
import json
import unittest
from analyze import contrast, direction, assess
from trial import DATA, validate


class Factorial(unittest.TestCase):
    def test_matching_pair(self):
        x = contrast(dict(SS=15,SC=16,CS=17,CC=14))
        self.assertEqual(x['I'],-4)
        self.assertEqual(direction(x),(1,-1))
        self.assertEqual(x['native'],-1)

    def test_common_gain_is_not_an_interaction(self):
        x = contrast(dict(SS=17,SC=16,CS=15,CC=14))
        self.assertEqual(x['I'],0)
        self.assertEqual(direction(x),(-1,-1))

    def test_tie(self):
        self.assertEqual(direction(contrast(dict(SS=16,SC=16,CS=16,CC=15))),(0,-1))

    def test_no_split_retains_source(self):
        d=dict(cpu_ns=1,search=dict(phases=[]))
        g=dict(prefix=[dict(id=0,lines=1,dug=1,cells=3)]*9,proposals=[[0,1]]*9,
               decisions=[d,d],worlds=[],rss=1)
        result=assess([dict(i=0,game=g)])
        self.assertEqual(result['no_split'],1)
        self.assertEqual(result['mean']['I']['mean'],0)
        self.assertEqual(result['CC']['completed'],1)

    def test_detect_mismatched_policy_and_reveal(self):
        with gzip.open(DATA/'batch0.jsonl.gz') as f:
            row=json.loads(next(f))
        validate(row)
        bad=copy.deepcopy(row)
        bad['game']['worlds'][0]['CC']['turns'][0]['id']=bad['game']['proposals'][-1][0]
        with self.assertRaises(AssertionError):
            validate(bad)
        row['game']['decisions'][0]['before']['bag_mask']=0
        with self.assertRaises(AssertionError):
            validate(row)


if __name__=='__main__':
    unittest.main()
