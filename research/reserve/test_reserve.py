"""Check the frozen experiment, its failure cases and its public observation interface."""
import csv
from hashlib import sha256
import json
import os
import subprocess
import unittest
import numpy as np

from draw import HERE,N,jobs,validate
from score import load,handle
from reserve import LAWS,blocks,law,tables,PPS
from evidence import forward
from intervene import verify,utility
from offer import evaluate

D=HERE/'results'
E=HERE/'development'


def read(path):
    return json.loads(path.read_bytes())


def rows(name):
    with (D/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Reserve(unittest.TestCase):
    def test_registration(self):
        m=read(D/'draw.json')
        self.assertEqual(m['freeze'],'667dee725396139c7679bade78c9baca806be606')
        self.assertEqual(sha256((D/'draw.json').read_bytes()).hexdigest(),
                         '77462f8884324e7e813fa58477bb404d08790430c597621a33a8d57ec67fc2c3')
        self.assertEqual(m['binaries']['play'],read(E/'binaries.json')['digkiwi-play'])
        self.assertEqual(sha256((E/'after.npz').read_bytes()).hexdigest(),read(E/'fit.json')['model'])
        self.assertEqual(len(set(m['seeds'])),N)
        validate(m['seeds'])
        self.assertEqual(list(jobs()),[(i,'wide') for i in range(N)])

    def test_provenance(self):
        for path in (HERE/'combo').glob('*.rs'):
            data=subprocess.check_output(['git','show','5e4c425e140cba7cee259d4569a2a9cd7c4ed8f3:research/bag_cap/'+path.name])
            self.assertEqual(path.read_bytes(),data)
        a=read(E/'isolation.json')
        self.assertTrue(any(x['changed'] and x['obs']['remaining']>3 for x in a['cases']))
        b=read(E/'masked.json')
        self.assertTrue(b['equal_to_original_masked'])
        self.assertEqual(b['summary'],dict(n=len(a['cases']),first_action=0,cost=0,nodes=0))

    def test_archive(self):
        p=read(D/'physics.json')
        x=read(D/'extended.json')
        for doc in (p,x):
            for k in ('ignored_inputs','mismatches'):
                self.assertEqual(doc['counts'][k],0)
        self.assertEqual(p['games_sha256'],sha256((D/'games.zip').read_bytes()).hexdigest())
        pairs=rows('paired')
        self.assertEqual(len(pairs),N)
        self.assertEqual(x['counts']['finish'],N)
        for k in ('original','glide'):
            self.assertEqual(x['counts'][k],sum(int(r['pieces']) for r in pairs))
        proof=rows('proof')
        self.assertEqual(len(proof),3*N)
        for i,r in enumerate(pairs):
            self.assertEqual(int(r['pieces']),int(r['guard']))
            for row,target in zip(proof[3*i:3*i+3],[159,175,int(r['pieces'])]):
                self.assertEqual((row['id'],int(row['target'])),(str(i),target))
                self.assertLessEqual(int(row['new']),int(row['base']))
                if target>=int(r['pieces']):
                    self.assertEqual(int(row['new']),int(r['pieces']))

    def test_dp(self):
        z=np.arange(7)
        for n in (159,175):
            self.assertEqual(sum(blocks(n)),n)
        for kind,tb in zip(LAWS,tables(159,100,180,4,10),strict=True):
            p=law(6,kind)
            self.assertGreaterEqual(p.min(),0.)
            for k in range(3):
                self.assertAlmostEqual(p@(z**k),law(6,'thin')@(z**k))
            self.assertAlmostEqual(tb.values[0],forward(kind,0)['hit'],places=14)
            self.assertTrue(all(np.diff(tb.values)>=0))
            self.assertLessEqual(tb.values[-1],4*tb.values[0]+1e-15)
            for t in range(6,151,6):
                self.assertFalse(tb.stop(t,0,100,0))
                self.assertFalse(tb.stop(t,0,52,1))
                self.assertFalse(tb.stop(t,0,10+(318-t)/PPS,1))
        self.assertTrue(handle('renewal',None,18,0,60,0,100,159))
        self.assertFalse(handle('guarded',None,18,0,60,0,100,159))
        self.assertFalse(handle('guarded',None,18,0,52,2,100,159))

    def test_sessions(self):
        s=read(D/'summary.json')['sessions']
        for r in rows('sessions'):
            self.assertEqual(int(r['i']),int(r['session'])*int(r['cap'])+int(r['start'])-1)
            self.assertGreaterEqual(float(r['budget_s']),float(r['left_s']))
            if r['reason']=='soft':
                self.assertIn(r['policy'],('renewal','guarded','reserve'))
                if r['policy']!='renewal':
                    self.assertLess(int(r['start']),int(r['cap']))
                    self.assertGreaterEqual(float(r['left_s'])+1e-6,10+int(r['target'])/PPS)
            if r['reason']=='hit':
                self.assertEqual(r['would_hit'],'1')
                self.assertEqual(r['goal'],r['digs'])
        a=s['159-100-180-4-0']
        h=read(D/'headroom.json')
        w=read(D/'witness.json')['180/4']
        for key in ('base','combo'):
            self.assertEqual(a[key]['slots'],90+h[key]['k'])
            self.assertEqual(a[key]['slots'],w[key]['hit'])
        self.assertEqual(h['stress']['exits']['150'],w['reserve']['soft'])
        self.assertGreater(h['stress']['needed'],max(h['stress']['last_max'].values()))

    def test_actions(self):
        cases,feats=verify(D,None)
        params=dict(np.load(E/'after.npz',allow_pickle=False))
        s=read(D/'intervention.json')
        gain=0.
        for r in rows('actions'):
            i,t=int(r['i']),int(r['t'])
            dig,x=zip(feats[i,t,0],feats[i,t,1])
            pred=evaluate(params,x,dig)
            self.assertEqual(int(pred['accept']),int(r['net']))
            y=[utility(b[-1][1])-utility(a[-1][1]) for a,b in cases[i]['history']]
            self.assertEqual(np.mean(y),float(r['utility']))
            gain+=pred['accept']*np.mean(y)
        self.assertAlmostEqual(s['rules']['net']['utility']['mean'],gain/N)
        self.assertEqual(len(cases),N)
        self.assertEqual(len(rows('worlds')),4*s['encoded'])

    @unittest.skipUnless(os.getenv('RESERVE_COMBO'),'build reserve_combo')
    def test_public(self):
        g,end,_=next(load(D))
        t=int(rows('paired')[0]['combo'])
        o=g[t]['observation']
        prompt=[g[0]['observation'],o,dict(o,seed=end['seed']),dict(o,next=o['next']+['I'])]
        raw=subprocess.check_output([os.environ['RESERVE_COMBO'],'--check','159'],
                        input=''.join(json.dumps(v)+'\n' for v in prompt),text=True)
        a,b,c,d=map(json.loads,raw.splitlines())
        self.assertFalse(a['stop'])
        self.assertTrue(b['stop'])
        self.assertEqual(c,dict(status='Invalid',stop=False))
        self.assertEqual(d,c)


if __name__=='__main__':
    unittest.main()
