"""Data integrity, public RPC and pre-committed assignment checks."""
import csv
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import unittest
from zipfile import ZipFile

import numpy as np

from draw import ARMS, HERE, N, jobs, name, validate
from timing import summary

D=HERE/'results'
E=HERE/'development'


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def read(path):
    return json.loads(path.read_bytes())


class Evidence(unittest.TestCase):
    def test_draw(self):
        d=read(D/'draw.json')
        self.assertEqual(d['freeze'],'2da0d370d5d831271a110c3fc2dcf9b7ff7908e8')
        self.assertEqual(d['sizes'],dict(wide=96,relay=96))
        validate(d['seeds'])
        self.assertEqual(len(set(jobs())),2*N)
        self.assertEqual(list(jobs())[:4],[(0,'wide'),(0,'relay'),(1,'relay'),(1,'wide')])

    def test_archive(self):
        seeds=read(D/'draw.json')['seeds']
        paired=rows(D/'paired.csv')
        self.assertEqual(len(paired),N*2)
        lookup={(int(r['i']),r['arm']):r for r in paired}
        self.assertEqual(set(lookup),set(jobs()))
        physics=read(D/'physics.json')
        self.assertEqual(sha256((D/'games.zip').read_bytes()).hexdigest(),physics['games_sha256'])
        total=0
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),4*N)
            for i,a in jobs():
                *game,end=map(json.loads,gzip.decompress(z.read(name(i,a))).splitlines())
                r=lookup[i,a]
                self.assertEqual((end['seed'],end['strategy'],end['pieces']),(seeds[i],a,int(r['pieces'])))
                self.assertEqual(end['status'],r['terminal'])
                self.assertEqual(int(r['hit']),int(end['status']=='finish' and end['pieces']<=161))
                digs=100-game[161]['observation']['remaining'] if end['pieces']>161 else end['cleared']
                self.assertEqual(int(r['digs']),digs)
                self.assertEqual(int(r['penalty']),end['pieces'] if end['status']=='finish' else 241)
                self.assertIsNone(end['bound'])
                self.assertTrue(all(len(t['observation']['next'])==5 for t in game))
                total+=int(r['pieces'])
        for source in (physics,read(D/'extended.json')):
            counts=source['counts']
            self.assertEqual((counts['mismatches'],counts['ignored_inputs']),(0,0))
        self.assertEqual(physics['counts']['locks'],total)

    def test_session_rules(self):
        paired={(r['arm'],int(r['i'])):r for r in rows(D/'paired.csv')}
        data=rows(D/'sessions.csv')
        for a in ARMS:
            for cap in (2,3):
                for budget in (65,100):
                    seen=set()
                    for row in data:
                        if (row['arm'],int(row['cap']),int(row['budget']))!=(a,cap,budget):
                            continue
                        t=int(row['i'])
                        seen.add(t)
                        self.assertEqual(int(row['session']),t//cap)
                        self.assertEqual(int(row['hit']),int(row['reason']=='finish'))
                        if row['reason']=='bound':
                            self.assertEqual(int(paired[a,t]['bound']),int(row['locks']))
                        if row['reason']=='finish':
                            self.assertEqual(int(paired[a,t]['hit']),1)
                    self.assertTrue(set(range(0,N,cap))<=seen<=set(range(N)))

    def test_forecasts(self):
        pairs=rows(D/'forks.csv')
        self.assertEqual(len(set((r['i'],r['t']) for r in pairs)),len(pairs))
        for r in pairs:
            approved=int(r['hits2'])>0 or (int(r['hits2'])==0 and int(r['digs2'])>=0)
            self.assertEqual(approved,int(r['accepted'])==1)
        effects=read(D/'effect.json')
        self.assertEqual(effects['first']['n'],effects['vetoed_first']['n']+effects['approved_first']['n'])
        self.assertEqual(effects['changed']['n'],effects['repeated']['n'])
        self.assertEqual(effects['changed']['n'],sum(int(r['accepted']) for r in pairs))

    def test_timing(self):
        timing=read(E/'timing.json')
        result=summary(np.array(read(E/'windows.json')['raw_ms']['wide_v2']),timing['raw'])
        for k,v in result.items():
            self.assertEqual(v,timing[k])

    @unittest.skipUnless(os.getenv('RELAY_DECIDE'),'set RELAY_DECIDE to run the binary')
    def test_process_reuse(self):
        with ZipFile(D/'games.zip') as z:
            fork=next(r for r in rows(D/'forks.csv') if int(r['accepted']))
            for a in ARMS:
                moves=tuple(map(json.loads,gzip.decompress(z.read(name(int(fork['i']),a))).splitlines()))
                o=moves[0]['observation']
                bad=[dict(o,next=o['next']+['J']),dict(o,next=o['next'][:-1]),
                     dict(o,seed='1'),dict(o,deadline=[]),dict(o,spawned=9)]
                t=int(fork['t'])
                indexes=[t,0,120,1,t,0]
                payload=''.join(json.dumps(v)+'\n' for v in bad+[moves[i]['observation'] for i in indexes])
                raw=subprocess.check_output([Path(os.environ['RELAY_DECIDE']),'--strategy',a],input=payload,text=True)
                responses=list(map(json.loads,raw.splitlines()))
                self.assertEqual([x['action'] for x in responses[:5]],['error']*5)
                self.assertEqual(responses[5:],[moves[i]['decision'] for i in indexes])


if __name__=='__main__':
    unittest.main()
