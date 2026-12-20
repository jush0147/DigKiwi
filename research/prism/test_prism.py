"""Consistency checks for the frozen strategy, pairings and interventions."""
import csv
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import unittest
from zipfile import ZipFile

from draw import HERE,N,ARMS,jobs,name,validate
from analyze import POINTS,PAIRS,base,link,read
from sub160.score import stop
from scout.collect import lines
from crossed import decompose,weights
from paired import OLD,packets
import numpy as np

D=HERE/'results'
E=HERE/'development'


def rows(file):
    with (D/file).open() as f:
        return list(csv.DictReader(f))


class Trial(unittest.TestCase):
    def test_registration(self):
        m=read(D/'draw.json')
        self.assertEqual(m['freeze'],'bc15de916ac01aafe2531116dc162cb2f74f7447')
        self.assertEqual(m['sizes'],dict.fromkeys(ARMS,60))
        self.assertEqual(sha256((D/'draw.json').read_bytes()).hexdigest(),
                         'eb0c6f52ab10cbed930f53179deb3ed2fc4675fffed7323ab68b3a38f289e372')
        self.assertEqual(m['binaries']['play'],read(E/'preflight.json')['binaries']['digkiwi-play'])
        validate(m['seeds'])
        self.assertEqual(len(set(jobs())),180)

    def test_traces(self):
        phy=read(D/'physics.json')
        extra=read(D/'extended.json')
        self.assertEqual(phy['games_sha256'],sha256((D/'games.zip').read_bytes()).hexdigest())
        self.assertEqual(phy['counts']['games'],3*N)
        for f in (phy,extra):
            self.assertEqual((f['counts']['ignored_inputs'],f['counts']['mismatches']),(0,0))
        for k in ('original','glide'):
            self.assertEqual(extra['counts'][k],phy['counts']['locks'])
        records={(int(r['i']),r['arm']):r for r in rows('paired.csv')}
        self.assertEqual(set(records),set(jobs()))
        proof=rows('streams.csv')
        routes={(int(r['i']),r['a'],r['b']):r for r in rows('routes.csv')}
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),6*N)
            for i,seed in enumerate(read(D/'draw.json')['seeds']):
                games={}
                for a in ARMS:
                    r=records[i,a]
                    moves,end,_=base.pack.split(z.read(name(i,a)),seed,a)
                    games[a]=moves
                    self.assertEqual(r['seed'],seed)
                    self.assertEqual(end['pieces'],int(r['pieces']))
                    self.assertEqual(int(r['hit']),int(end['status']=='finish' and end['pieces']<=159))
                    self.assertEqual(int(r['bound159']),stop(moves))
                    for t in POINTS:
                        d=100-moves[t]['observation']['remaining'] if len(moves)>t else end['cleared']
                        self.assertEqual(int(r[f'D{t}']),d)
                self.assertEqual(link(games),[int(proof[i][k]) for k in ['shared_draws','shared_holes']])
                for a,b in PAIRS:
                    first=base.first(games[a],games[b])
                    self.assertEqual(routes[i,a,b]['locked'],'' if first is None else str(first))

    def test_sessions(self):
        s=read(D/'summary.json')
        records={(r['arm'],r['i']):r for r in rows('paired.csv')}
        detail=rows('sessions.csv')
        for r in detail:
            ref=records[r['arm'],r['i']]
            self.assertEqual(int(r['session']),int(r['i'])//int(r['cap']))
            self.assertLessEqual(int(r['locks']),159)
            self.assertEqual(int(r['hit']),int(r['reason']=='finish'))
            if r['reason']=='bound':
                self.assertEqual(int(r['locks']),int(ref['bound159']))
            if r['reason']=='finish':
                self.assertEqual(ref['hit'],'1')
        for a in ARMS:
            for k,v in s[a]['sessions'].items():
                sub=[r for r in detail if r['arm']==a and k==r['cap']+'-'+r['budget']]
                self.assertEqual((v['n'],v['starts'],v['hits']),
                                 (len({r['session'] for r in sub}),len(sub),sum(int(r['hit']) for r in sub)))

    def test_interventions(self):
        for arm in ('scout','prism'):
            first={int(r['i']):r for r in rows('routes.csv') if r['a']==arm and r['b']=='wide'}
            cases=rows(arm+'-interventions.csv')
            report=read(D/(arm+'-interventions.json'))
            ids=[int(r['i']) for r in cases]
            self.assertEqual(sorted(ids+list(map(int,report['excluded']))),list(range(N)))
            for r in cases:
                i=int(r['i'])
                self.assertEqual(r['locked'],first[i]['locked'])
                self.assertEqual(first[i]['live'],'1')
                for h in (20,42):
                    if r['reunion'] and int(r['reunion'])<=h:
                        self.assertEqual(r['single'+str(h)],r['wide'+str(h)])
            grid=[r for r in rows('grid.csv') if r['arm']==arm]
            self.assertEqual([(int(r['i']),int(r['pieces']),int(r['holes'])) for r in grid],
                             [(i,p,h) for i in ids for p in range(2) for h in range(2)])
            for r in grid:
                if int(r['merged']):
                    self.assertEqual(r['wide'],r['single'])
                if arm=='prism':
                    self.assertIn(int(r['shared']),range(600))
                    self.assertIn(int(r['rank']),range(1,6))
                    self.assertIn(int(r['gap']),range(221))

    def test_components(self):
        # Enumerate all *independent* draws of two fair binary factors.
        from itertools import product
        g=np.array([[(p,h) for p in pp for h in hh] for pp in product([-1,1],repeat=2)
                    for hh in product([-1,1],repeat=2)])
        w=weights(range(len(g)))/len(g)
        p,h=g[:,:,0],g[:,:,1]
        for j,x in enumerate((p,h,p*h)):
            c=decompose(w,x)
            v=[c[k]['value'] for k in ('pieces','holes','interaction')]
            np.testing.assert_allclose(v,np.eye(3)[j])
            self.assertEqual(c['between']['value'],0)
            self.assertEqual(c['within']['value'],1)

    def test_guard(self):
        records=[r[2:] for r in lines(E/'prefix.jsonl.gz')]
        records.extend(r['probe'] for r in lines(D/'grid.jsonl.gz'))
        counts=[0]*3
        for play,log,meta in records:
            changed,rank,gap,n,active,total,best,positive=meta
            counts[changed]+=1
            if not changed:
                continue
            self.assertIn(n,range(7,13))
            votes=[(mean,tail) for j,merged,mean,tail in log if j==0 and not merged]
            self.assertEqual(len(votes),active)
            self.assertEqual(sum(j==0 for j,*_ in log),n)
            gains=[x+int(y/1000) for x,y in votes]
            self.assertEqual(sum(gains),total)
            self.assertEqual(max([0]+gains),best)
            self.assertEqual(sum(g>0 for g in gains),positive)
            accept=(active>=3 and positive>=2 and sum(y for x,y in votes)>0
                    and sum(x for x,y in votes)>=-50*n and total-best>(n-1)*(20+gap//4))
            self.assertEqual(accept,changed==2)
            if accept:
                self.assertEqual(play['inputs'],next(k for j,_,_,k in log if j==rank))
        self.assertTrue(all(counts))

    def test_history(self):
        jobs=list(packets(OLD))
        logs=lines(E/'prefix.jsonl.gz')
        self.assertEqual(len(jobs),175)
        self.assertEqual(len(logs),148)
        obs={tuple(idx[:2]):job['observed'] for idx,job in jobs}
        self.assertEqual(set(obs),{(i,t) for i,t,*_ in logs})
        if os.getenv('PRISM_DECIDE'):
            prompt=''.join(json.dumps(obs[i,t])+chr(10) for i,t,*_ in reversed(logs))
            got=subprocess.check_output([os.environ['PRISM_DECIDE'],'--strategy','prism'],text=True,input=prompt)
            self.assertEqual(list(map(json.loads,got.splitlines())),[r[2] for r in reversed(logs)])

    def test_latency(self):
        serial=read(D/'latency.json')
        s=read(D/'summary.json')
        for arm in ARMS:
            self.assertEqual(len(read(E/'timing.json')['raw'][arm]),521)
            self.assertEqual(serial[arm]['n'],s[arm]['before_bound']['over250'])

    @unittest.skipUnless(os.getenv('PRISM_DECIDE'),'set PRISM_DECIDE to check public RPC')
    def test_rpc(self):
        with ZipFile(D/'games.zip') as z:
            for a in ARMS:
                *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
                o=moves[0]['observation']
                invalid=[dict(o,seed='0'),dict(o,mask=3),dict(o,spawned=9),dict(o,deadline=[]),
                         dict(o,next=o['next']+['Z']),dict(o,next=o['next'][:-1])]
                order=[0,7,8,19,20,35,36,55,56,119,120,133,134,0,35,55,157]
                payload=''.join(json.dumps(x)+'\n' for x in invalid+[moves[i]['observation'] for i in order])
                got=list(map(json.loads,subprocess.check_output([os.environ['PRISM_DECIDE'],'--strategy',a],
                    input=payload,text=True).splitlines()))
                self.assertEqual([v['action'] for v in got[:len(invalid)]],['error']*len(invalid))
                self.assertEqual(got[len(invalid):],[moves[i]['decision'] for i in order])


if __name__=='__main__':
    unittest.main()
