"""Run from the repository root with python3 research/reach/test_study.py."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from draw import HERE, jobs, name, N
from effects import paired_auc
from reserve import consider
from resample import worlds


DATA = HERE / "results"


def records(file):
    with (DATA/file).open() as f:
        return list(csv.DictReader(f))


class ForecastTests(unittest.TestCase):
    def test_pairs(self):
        # Leave out the same seed, other progress and missing labels.
        def row(seed,c,event,x):
            return dict(seed=seed,c=c,y=event,exchange=x,frontier=x,mean=x,moment=x,mix=x)
        rows = [row(0,10,True,2),row(0,10,False,3),row(1,10,False,1),
                row(2,10,False,2),row(3,11,True,0),row(4,10,None,5)]
        out = paired_auc(rows,lambda r:r['y'])
        self.assertEqual((out['n'],out['positive'],out['pairs'],out['mix']), (5,2,2,.75))
        self.assertIsNone(paired_auc(rows,lambda r:False)['mix'])

    @patch('reserve.subprocess.check_output')
    def test_reserve(self, rpc):
        def ask(t,ms,h=161,remaining=60):
            return consider(dict(locked=t,remaining=remaining),ms,10000,h,Path('rpc'))
        self.assertIsNone(ask(79,106500))
        self.assertIsNone(ask(121,106500))
        self.assertIsNone(ask(100,107001))
        self.assertFalse(ask(100,105999))
        self.assertFalse(ask(100,106500,175))
        rpc.assert_not_called()
        rpc.return_value = b'null'
        self.assertFalse(ask(100,106000))
        rpc.return_value = b'[0,7000,8000]'
        self.assertTrue(ask(100,106000))
        self.assertTrue(ask(100,116000,175))
        self.assertFalse(ask(100,107000,remaining=41))
        self.assertEqual(json.loads(rpc.call_args.kwargs['input']),dict(locked=100,remaining=41))


class EvidenceTests(unittest.TestCase):
    def test_complete_assignment(self):
        manifest=json.loads((DATA/'draw.json').read_bytes())
        seeds=manifest['seeds']
        self.assertEqual(len(set(seeds)),N)
        self.assertEqual(manifest['freeze'],'f66997efbdb910b1affc6bc7de91444cab526733')
        digest=json.loads((DATA/'physics.json').read_bytes())['games_sha256']
        self.assertEqual(hashlib.sha256((DATA/'games.zip').read_bytes()).hexdigest(),digest)
        by_id={(int(r['i']),r['arm']):r for r in records('paired.csv')}
        self.assertEqual(set(by_id),set(jobs()))
        with ZipFile(DATA/'games.zip') as z:
            self.assertEqual(len(z.namelist()),4*N)
            for i,a in jobs():
                lines=gzip.decompress(z.read(name(i,a))).splitlines()
                end=json.loads(lines[-1])
                row=by_id[i,a]
                self.assertEqual((end['seed'],end['strategy'],end['pieces']),
                                 (seeds[i],a,int(row['locks175'])))
                self.assertEqual(int(row['hit']),int(end['status']=='finish' and end['pieces']<=161))
                self.assertEqual(int(row['finish175']),int(end['status']=='finish'))
                if end['pieces']>161:
                    self.assertEqual(int(row['digs']),100-json.loads(lines[161])['observation']['remaining'])
        for a in ('pivot','reach'):
            rows=[r for r in records('sessions.csv') if r['scenario']=='main' and r['arm']==a]
            self.assertEqual({int(r['session']) for r in rows},set(range(N//2)))
            self.assertTrue(all(int(r['index'])//2==int(r['session']) for r in rows))

    def test_interventions(self):
        changed=[r for r in records('decisions.csv') if int(r['changed'])]
        with gzip.open(DATA/'jobs.jsonl.gz') as f:
            forks=list(map(json.loads,f))
        with ZipFile(DATA/'games.zip') as z:
            for row,job,sim in zip(changed,forks,records('synthetic.csv'),strict=True):
                i,t=int(row['i']),int(row['t'])
                turns=list(map(json.loads,gzip.decompress(z.read(name(i,'pivot'))).splitlines()[:t+1]))
                self.assertEqual(job['prefix'],[u['decision']['inputs'] for u in turns[:t]])
                self.assertEqual(job['observed'],turns[t]['observation'])
                self.assertEqual(job['actions'][0],turns[t]['decision']['inputs'])
                self.assertNotEqual(*job['actions'])
                self.assertEqual((int(sim['i']),int(sim['t'])),(i,t))
                self.assertEqual(bool(sim['forecast']),row['stage']=='7')
                keys=worlds(job['observed'])
                self.assertEqual(keys,worlds(dict(reversed(list(job['observed'].items())))))
                self.assertEqual(len(set(keys)),32)


class PriorityTests(unittest.TestCase):
    def test_distinct_wide_draw_and_results(self):
        data=HERE/'wide'
        info=json.loads((data/'draw.json').read_bytes())
        self.assertEqual(info['freeze'],'5294f6eb2d4e2f035305b7c0ccbcf6381c0955e8')
        self.assertEqual(len(set(info['seeds'])),48)
        original=json.loads((DATA/'draw.json').read_bytes())
        self.assertTrue(set(info['seeds']).isdisjoint(original['seeds']))
        self.assertEqual(info['binaries']['wide'],original['binary_sha256'])
        self.assertNotEqual(info['binaries']['wide'],info['binaries']['priority'])
        with (data/'differences.csv').open() as f:
            differences=list(csv.DictReader(f))
        summary=json.loads((data/'summary.json').read_bytes())
        self.assertEqual(len(differences),48)
        self.assertEqual(sum(bool(r['first_locked']) for r in differences),summary['changed'])
        self.assertAlmostEqual(sum(int(r['delta']) for r in differences)/48,summary['D']['difference'])
        for arm in ('wide','priority'):
            for cap in (2,3):
                t=summary[arm]['sessions'][str(cap)]
                self.assertEqual(t['sessions']*cap,48)
                self.assertLessEqual(t['starts'],48)

    def test_bfs_regression(self):
        old=json.loads((DATA/'scan.json').read_bytes())
        patch=json.loads((DATA/'priority.json').read_bytes())
        for arm in ('pivot','reach'):
            self.assertEqual(sum(old[arm].values()),144*160)
            self.assertEqual(sum(patch['scan'][arm].values()),144*160)
            self.assertEqual(old[arm]['unsupported'],patch['scan'][arm]['unsupported'])
        self.assertEqual(patch['mismatches'],[])
        self.assertEqual(patch['exceptions'],[])
        witness=next(r for r in patch['decisions']['differences'] if (r['i'],r['t'])==(112,110))
        self.assertEqual(witness['pivot'],witness['patched'])
        self.assertNotEqual(witness['frozen'],witness['patched'])
        for arm in json.loads((DATA/'follow.json').read_bytes()).values():
            self.assertEqual(arm['focus20']['losses'],32)


if __name__=='__main__':
    unittest.main()
