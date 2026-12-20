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
from panel import games

D=HERE/'results'
E=HERE/'development'


def rows(file):
    with (D/file).open() as f:
        return list(csv.DictReader(f))


class Trial(unittest.TestCase):
    def test_registration(self):
        m=read(D/'draw.json')
        self.assertEqual(m['freeze'],'35da573ca2b4cc3f25edf9c8655aaa826cdd3396')
        self.assertEqual(m['sizes'],dict.fromkeys(ARMS,48))
        self.assertEqual(sha256((D/'draw.json').read_bytes()).hexdigest(),
                         'a6b2797d7149360e289730644241428c0d78d96da8a0a4e165ee3ec458fed620')
        self.assertEqual(m['binaries']['play'],read(E/'preflight.json')['binaries']['digkiwi-play'])
        validate(m['seeds'])
        self.assertEqual(len(set(jobs())),192)

    def test_traces(self):
        phy=read(D/'physics.json')
        extra=read(D/'extended.json')
        self.assertEqual(phy['games_sha256'],sha256((D/'games.zip').read_bytes()).hexdigest())
        self.assertEqual(phy['counts']['games'],4*N)
        for f in (phy,extra):
            self.assertEqual((f['counts']['ignored_inputs'],f['counts']['mismatches']),(0,0))
        for k in ('original','glide'):
            self.assertEqual(extra['counts'][k],phy['counts']['locks'])
        records={(int(r['i']),r['arm']):r for r in rows('paired.csv')}
        self.assertEqual(set(records),set(jobs()))
        proof=rows('streams.csv')
        routes={(int(r['i']),r['a'],r['b']):r for r in rows('routes.csv')}
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),8*N)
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
                    if (a,b)==('orbit','wide') and first is not None:
                        item=games[b][first]
                        self.assertIn(item['mask'].bit_count(),(3,4))
                        self.assertEqual(item['observation'],games[a][first]['observation'])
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

    def test_stages(self):
        def u(x):
            return x[0]+2*x[1]+4*x[2]
        observations=[]
        for source in ('scout','prism'):
            old=dict(games(source))
            for r in lines(E/(source+'.jsonl.gz')):
                if r['t'] is not None:
                    observations.append(old[r['i']][r['t']]['observation'])
        self.assertEqual(len(observations),85)
        history=lines(E/'bag.jsonl.gz')
        short=[]
        for decision,log,alloc in history:
            spent,j,first,confirm,deep,best,cut,choice=alloc
            self.assertEqual(len(log),{64:14,192:46,768:82}[spent])
            score=[sum(u(x[k]) for x in log[6:14]) for k in range(4)]
            margin=[20+x[1]//4 for x in log[:4]]
            self.assertEqual(j,max(range(1,4),key=lambda k:score[k]-8*margin[k]))
            self.assertEqual(first,score[j]-score[0])
            self.assertEqual(cut,margin[j])
            self.assertEqual(first>8*cut,spent>=192)
            self.assertEqual(confirm,sum(u(b)-u(a) for a,b in log[14:46]))
            self.assertEqual(confirm>32*cut,spent==768)
            gain=[u(b)-u(a) for a,b in log[46:]]
            progress=sum(b[0]-a[0] for a,b in log[46:])
            self.assertEqual((deep,best),(sum(gain),max([0]+gain)))
            ok=progress>=-1800 and deep>progress and deep-best>35*cut
            self.assertEqual(choice,j if ok else 0)
            self.assertEqual(decision['inputs'],log[choice][3])
            short.append(log[j if spent==768 else 0][3])
        self.assertEqual(len(history),len(observations))
        if os.getenv('STRATA_DECIDE'):
            payload=''.join(json.dumps(o)+chr(10) for o in reversed(observations))
            for arm in ('strata','strataxl'):
                out=subprocess.check_output([os.environ['STRATA_DECIDE'],'--strategy',arm],
                                            input=payload,text=True)
                got=list(map(json.loads,out.splitlines()))[::-1]
                if arm=='strata':
                    self.assertEqual([x['inputs'] for x in got],short)
                else:
                    self.assertEqual(got,[x[0] for x in history])

    def test_factorial(self):
        import numpy as np
        from cross import parts
        rest=np.array([-1.,1.])[:,None,None]
        bag=np.array([-1.,1.])[None,:,None]
        # Only a bag effect. Every balanced sample cancels it.
        c=parts(bag+0*rest)
        self.assertEqual((c['total'],c['balanced'],c['exhaustive']),(1,0,0))
        # Only a rest effect. Reusing one remainder halves the effective count.
        c=parts(rest+0*bag)
        self.assertEqual((c['total'],c['balanced'],c['exhaustive']),(2,2,4))
        # Average over every iid pair of remainders. Pure interaction
        # disappears on enumerating all orders under the same remainder.
        cases=[parts(bag*np.array([a,b])[:,None,None]) for a in (-1,1) for b in (-1,1)]
        expected=dict(main=0,rest=0,interaction=1,total=1,balanced=1,exhaustive=0)
        for k,v in expected.items():
            self.assertAlmostEqual(sum(c[k] for c in cases)/4,v)

    def test_clock(self):
        times=read(D/'clock.json')
        for arm in ARMS:
            basecase=times['reference'][arm]['0']
            primary=read(D/'summary.json')[arm]['sessions']['4-100']
            self.assertEqual(basecase['starts'],primary['starts'])
            self.assertAlmostEqual(basecase['elapsed_s'],primary['mean_elapsed_s'],places=3)
            self.assertEqual(len(times['stress'][arm]),18)
            for x in times['reference'][arm].values():
                self.assertLessEqual(x['slots159'],x['starts'])
                self.assertEqual(x['starts'],sum(x['ends'].values()))

    def test_latency(self):
        serial=read(D/'latency.json')
        s=read(D/'summary.json')
        for arm in ARMS:
            self.assertEqual(len(read(E/'timing.json')['raw'][arm]),521)
            self.assertEqual(serial[arm]['n'],s[arm]['before_bound']['over250'])

    @unittest.skipUnless(os.getenv('STRATA_DECIDE'),'set STRATA_DECIDE to check public RPC')
    def test_rpc(self):
        with ZipFile(D/'games.zip') as z:
            for a in ARMS:
                *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
                o=moves[0]['observation']
                invalid=[dict(o,seed='0'),dict(o,mask=3),dict(o,spawned=9),dict(o,deadline=[]),
                         dict(o,next=o['next']+['Z']),dict(o,next=o['next'][:-1])]
                order=[0,7,8,19,20,35,36,55,56,119,120,133,134,0,35,55,157]
                payload=''.join(json.dumps(x)+'\n' for x in invalid+[moves[i]['observation'] for i in order])
                got=list(map(json.loads,subprocess.check_output([os.environ['STRATA_DECIDE'],'--strategy',a],
                    input=payload,text=True).splitlines()))
                self.assertEqual([v['action'] for v in got[:len(invalid)]],['error']*len(invalid))
                self.assertEqual(got[len(invalid):],[moves[i]['decision'] for i in order])


if __name__=='__main__':
    unittest.main()
