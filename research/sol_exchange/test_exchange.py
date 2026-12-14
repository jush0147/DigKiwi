import unittest
from copy import deepcopy
from join import *
from negative import check_negative


class Test(unittest.TestCase):
    def test_cannot_read_head_before_lock_three(self):
        c=json.loads(blob(A,'research/nine/p1/case.json'))
        leaves=[x for x in c['policies'] if x['pick']==40]
        compile_policy(leaves)
        for i in range(3):
            bad=deepcopy(leaves)
            bad[0]['actions'][i]='[Right]'
            with self.assertRaises(AssertionError):
                compile_policy(bad)

    def test_all_positive_controls(self):
        # A positive control must never be ruled out by our relaxation.
        rows=map(json.loads,(D/'requests.jsonl').read_text().splitlines())
        certs=map(json.loads,(D/'neon.jsonl').read_text().splitlines())
        checked=0
        for r,c in zip(rows,certs,strict=True):
            if c['status']=='FOUND':
                self.assertEqual(check_negative(r)['status'],'UNKNOWN')
                checked+=1
        self.assertEqual(checked,46)

    def test_not_all_worlds_are_compatible(self):
        paths={'II':[['Left'],['HD']], 'IS':[['Right'],['HD']]}
        self.assertEqual(len(best(paths,0)),1)
        self.assertEqual(len(best(paths,1)),1)
        self.assertEqual(len(best(paths,2)),2)

    def test_support(self):
        self.assertEqual(astra()+sol(),list(map(json.loads,(D/'requests.jsonl').read_text().splitlines())))


if __name__=='__main__':
    unittest.main()
