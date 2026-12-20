"""Evidence consistency and optional out-of-order tests against the pinned binaries."""
from collections import Counter
import csv
import gzip
from hashlib import sha256,shake_256
import json
import os
from pathlib import Path
import struct
import subprocess
import unittest
from zipfile import ZipFile

from draw import HERE,N,ARMS,ORDERS,jobs,name,validate
from analyze import POINTS,PAIRS,base,link,read
from sub160.score import stop

D=HERE/'results'
E=HERE/'development'


def rows(file):
    with (D/file).open() as f:
        return list(csv.DictReader(f))


class Trial(unittest.TestCase):
    def test_draw(self):
        manifest=read(D/'draw.json')
        self.assertEqual(manifest['freeze'],'69679644864f0a8b5c10358861dc6b5077bf4541')
        self.assertEqual(sha256((D/'draw.json').read_bytes()).hexdigest(),'4bf4a832752138f416a1f5e708a39ba97ff2b96c6cd1e39d53af28c9703fd8af')
        self.assertEqual(manifest['sizes'],dict.fromkeys(ARMS,120))
        validate(manifest['seeds'])
        # Extra post-draw check beyond calibration, with no replacements.
        dev=struct.unpack('<262144Q',shake_256(b'neon-dev-01').digest(8*262144))
        self.assertTrue(set(map(int,manifest['seeds'])).isdisjoint(dev))
        order=list(jobs())
        self.assertEqual(len(set(order)),3*N)
        self.assertEqual(Counter(tuple(a for _,a in order[t:t+3]) for t in range(0,3*N,3)),
                         Counter(dict.fromkeys(ORDERS,20)))

    def test_history(self):
        h=read(E/'historical.json')
        phases=read(E/'phases.json')
        self.assertEqual((h['all']['wins'],h['all']['ties'],h['all']['losses']),(257,19,110))
        self.assertEqual(h['audit']['n'],228)
        for key in h:
            g=h[key]
            self.assertAlmostEqual(phases[key]['pieces'],g['sprint']['mean']-g['wide_v2']['mean'])
            for k in ('le159','le165','le167','le170','le175'):
                hits=phases[key][k]
                for a,only in [('sprint','sprint_only'),('wide_v2','wide_only')]:
                    self.assertEqual(g[a][k],hits['both']+hits[only])
        self.assertEqual([read(E/'preflight.json')[a]['pieces'] for a in ARMS],[163,159,164])

    def test_games(self):
        phy=read(D/'physics.json')
        extra=read(D/'extended.json')
        self.assertEqual(phy['games_sha256'],sha256((D/'games.zip').read_bytes()).hexdigest())
        for f in (phy,extra):
            c=f['counts']
            self.assertEqual((c['ignored_inputs'],c['mismatches']),(0,0))
        self.assertEqual(phy['counts']['games'],3*N)
        seeds=read(D/'draw.json')['seeds']
        data=rows('paired.csv')
        self.assertEqual(len(data),3*N)
        self.assertEqual({(int(r['i']),r['arm']) for r in data},set(jobs()))
        records={(int(r['i']),r['arm']):r for r in data}
        proof=rows('streams.csv')
        routes=rows('routes.csv')
        self.assertEqual(len(routes),3*N)
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),6*N)
            for i,seed in enumerate(seeds):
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
                    r=next(x for x in routes if x['a']==a and x['b']==b and int(x['i'])==i)
                    first=base.first(games[a],games[b])
                    self.assertEqual(r['locked'],'' if first is None else str(first))
                    if (a,b)==('sprint','wide_v2') and first is not None:
                        self.assertLess(first,104)

    def test_windows(self):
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
            self.assertEqual(s[a]['before_bound']['n'],sum(int(r['bound159']) for r in records.values() if r['arm']==a))
            for k,v in s[a]['sessions'].items():
                sub=[r for r in detail if r['arm']==a and k==r['cap']+'-'+r['budget']]
                self.assertEqual((v['n'],v['starts'],v['hits']),
                                 (len({r['session'] for r in sub}),len(sub),sum(int(r['hit']) for r in sub)))

    def test_cross(self):
        cases=rows('cross.csv')
        report=read(D/'cross.json')
        excluded=report['excluded']
        self.assertEqual(len(cases),report['n'])
        self.assertEqual(sorted([int(r['i']) for r in cases]+excluded),list(range(N)))
        original={r['i']:r for r in rows('routes.csv') if (r['a'],r['b'])==('sprint','wide_v2')}
        for r in cases:
            self.assertEqual(r['locked'],original[r['i']]['locked'])
            for a in ('ss','sw','ww','ws'):
                v=[0]+[int(r[a+str(t)]) for t in (14,28,42)]
                self.assertTrue(all(0<=y-x<=14 for x,y in zip(v,v[1:])))
        for t in ('14','28','42'):
            interaction=[int(r['ss'+t])-int(r['ws'+t])-int(r['sw'+t])+int(r['ww'+t]) for r in cases]
            self.assertAlmostEqual(sum(interaction)/len(cases),report[t]['interaction']['mean'])

    def test_matched(self):
        t=read(D/'timing.json')
        for a in ARMS:
            self.assertEqual(len(t['raw'][a]),521)
        self.assertEqual(t['phases']['0-240']['changes']['wide_v2'],0)
        self.assertEqual(t['phases']['104-240']['n'],209)
        self.assertEqual(t['phases']['104-240']['changes']['sprint'],0)

    @unittest.skipUnless(os.getenv('SPRINT_BIN'),'set SPRINT_BIN to check public RPCs')
    def test_rpc(self):
        with ZipFile(D/'games.zip') as z:
            for a in ARMS:
                exe=Path(os.environ['SPRINT_BIN'])/('sprint-decide' if a=='sprint' else 'windows-decide')
                *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
                o=moves[0]['observation']
                invalid=[dict(o,seed='0'),dict(o,mask=3),dict(o,spawned=9),dict(o,deadline=[]),
                         dict(o,next=o['next']+['Z']),dict(o,next=o['next'][:-1])]
                order=[0,8,55,56,79,80,103,104,137,0,55,104,157]
                payload=''.join(json.dumps(x)+'\n' for x in invalid+[moves[i]['observation'] for i in order])
                got=list(map(json.loads,subprocess.check_output([exe,'--strategy',a],
                    input=payload,text=True).splitlines()))
                self.assertEqual([v['action'] for v in got[:len(invalid)]],['error']*len(invalid))
                self.assertEqual(got[len(invalid):],[moves[i]['decision'] for i in order])


if __name__=='__main__':
    unittest.main()
