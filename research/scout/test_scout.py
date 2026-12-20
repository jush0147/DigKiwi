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
from scout.fit import fit,training,choose

D=HERE/'results'
E=HERE/'development'


def rows(file):
    with (D/file).open() as f:
        return list(csv.DictReader(f))


class Trial(unittest.TestCase):
    def test_registration(self):
        m=read(D/'draw.json')
        self.assertEqual(m['freeze'],'8483641eaee2066c9827774751644fc6ee674c98')
        self.assertEqual(m['sizes'],dict.fromkeys(ARMS,60))
        self.assertEqual(sha256((D/'draw.json').read_bytes()).hexdigest(),
                         '1ba78cc8633daea5de891064182100bb6b2df2c156f8bc67500b358880a6ff70')
        self.assertEqual(m['binaries']['play'],read(E/'preflight.json')['binaries']['digkiwi-play'])
        validate(m['seeds'])
        self.assertEqual(len(set(jobs())),180)

    def test_fit(self):
        branches=lines(E/'branches.jsonl.gz')
        self.assertEqual((len(branches),sum(len(r['results']) for r in branches)),(1116,520))
        train=training(E,branches)
        self.assertEqual(train,training(E,[r for r in branches if r['study']!='sprint3']))
        self.assertEqual(len(train),824)
        model=read(E/'fit.json')
        w=fit(train)
        self.assertEqual(w.tolist(),model['coef'])
        self.assertEqual(sha256((E/'weights.txt').read_bytes()).hexdigest(),model['weights_sha256'])
        for r in branches:
            self.assertTrue(1<=len(r['offers'])<=3)
            self.assertEqual(len(r['offers']),len(set(tuple(o[1]) for o in r['offers'])))
            for m in r['results']:
                self.assertEqual(len(m['turns']),19)
                if m['reunion']:
                    self.assertEqual(r['wide'],m['digs'])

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

    def test_single_change(self):
        cases=rows('interventions.csv')
        summary=read(D/'interventions.json')
        self.assertEqual(sorted([int(r['i']) for r in cases]+list(map(int,summary['excluded']))),list(range(N)))
        first={r['i']:r for r in rows('routes.csv') if r['a']=='scout' and r['b']=='wide'}
        w=fit(training(E,lines(E/'branches.jsonl.gz')))
        for r,(play,pool) in zip(cases,lines(D/'first_offers.jsonl.gz'),strict=True):
            self.assertEqual(r['locked'],first[r['i']]['locked'])
            self.assertEqual(first[r['i']]['live'],'1')
            j=choose(dict(offers=pool),w,'scout',7)
            self.assertNotEqual(j,0)
            self.assertEqual(play['inputs'],pool[j][1])
            for n in (20,42):
                if r['reunion'] and int(r['reunion'])<=n:
                    self.assertEqual(r['single'+str(n)],r['wide'+str(n)])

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

    def test_resampled(self):
        from scout.resample import packets
        src=dict((tuple(i),job) for i,job in packets(E))
        out=lines(E/'resampled.jsonl.gz')
        self.assertEqual(len(src),len(out))
        self.assertEqual(set(src),set(tuple(r['id']) for r in out))
        for r in out:
            job=src[tuple(r['id'])]
            digest=sha256(json.dumps(job,sort_keys=True).encode()).hexdigest()
            self.assertEqual(r['sha256'],digest)
            self.assertEqual(len(r['replicates']),2)
            for pair in r['replicates']:
                self.assertEqual(len(pair),2)
                for seq,top in pair:
                    self.assertFalse(top)
                    self.assertEqual(len(seq),20)
                    self.assertTrue(all(y-x in (0,1) for x,y in zip([0]+seq,seq)))

    def test_latency(self):
        serial=read(D/'latency.json')
        s=read(D/'summary.json')
        for arm in ARMS:
            self.assertEqual(len(read(E/'timing.json')['raw'][arm]),521)
            self.assertEqual(serial[arm]['n'],s[arm]['before_bound']['over250'])

    @unittest.skipUnless(os.getenv('SCOUT_DECIDE'),'set SCOUT_DECIDE to check public RPC')
    def test_rpc(self):
        with ZipFile(D/'games.zip') as z:
            for a in ARMS:
                *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
                o=moves[0]['observation']
                invalid=[dict(o,seed='0'),dict(o,mask=3),dict(o,spawned=9),dict(o,deadline=[]),
                         dict(o,next=o['next']+['Z']),dict(o,next=o['next'][:-1])]
                order=[0,7,8,19,20,35,36,55,56,119,120,0,35,55,157]
                payload=''.join(json.dumps(x)+'\n' for x in invalid+[moves[i]['observation'] for i in order])
                got=list(map(json.loads,subprocess.check_output([os.environ['SCOUT_DECIDE'],'--strategy',a],
                    input=payload,text=True).splitlines()))
                self.assertEqual([v['action'] for v in got[:len(invalid)]],['error']*len(invalid))
                self.assertEqual(got[len(invalid):],[moves[i]['decision'] for i in order])


if __name__=='__main__':
    unittest.main()
