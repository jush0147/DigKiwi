"""Checks for the sub-160 study, including separation of the two deadlines."""
import csv
import gzip
from hashlib import sha256
import json
import os
import subprocess
import unittest
from zipfile import ZipFile

import numpy as np

from draw import HERE,N,ARMS,jobs,name,validate
from score import excluded,stop,progress,base

D=HERE/'results'
E=HERE/'development'


def read(path):
    return json.loads(path.read_bytes())


def rows(file):
    with (D/file).open() as f:
        return list(csv.DictReader(f))


class Trial(unittest.TestCase):
    def test_assignments(self):
        m=read(D/'draw.json')
        self.assertEqual(m['freeze'],'5a742bf45fca7168b9f26846cb12ed4f72eff5e4')
        self.assertEqual(m['sizes'],{'wide':60,'carry':60})
        validate(m['seeds'])
        self.assertEqual(len(set(jobs())),120)
        self.assertEqual(sha256((E/'carry.txt').read_bytes()).hexdigest(),read(E/'fit.json')['model'])
        self.assertEqual(read(E/'stress.json')['games'],870)

    def test_archives(self):
        phy=read(D/'physics.json')
        extra=read(D/'extended.json')
        self.assertEqual(phy['games_sha256'],sha256((D/'games.zip').read_bytes()).hexdigest())
        for f in (phy,extra):
            c=f['counts']
            self.assertEqual((c['ignored_inputs'],c['mismatches']),(0,0))
        seeds=read(D/'draw.json')['seeds']
        paired=rows('paired.csv')
        self.assertEqual(len(paired),2*N)
        self.assertEqual(set(jobs()),{(int(r['i']),r['arm']) for r in paired})
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),4*N)
            for r in paired:
                i,a=int(r['i']),r['arm']
                moves,end,_=base.pack.split(z.read(name(i,a)),seeds[i],a)
                self.assertEqual(end['pieces'],int(r['pieces']))
                self.assertEqual(int(r['hit']),int(end['status']=='finish' and end['pieces']<=159))
                d=100-moves[159]['observation']['remaining'] if len(moves)>159 else end['cleared']
                self.assertEqual(int(r['D159']),d)
                self.assertEqual(int(r['bound159']),stop(moves))
                self.assertTrue(all(len(t['observation']['next'])==5 for t in moves))
                self.assertEqual(int(r['joint']),sum(all(
                    moves[j]['observation']['remaining']-
                    (moves[j+k]['observation']['remaining'] if j+k<len(moves) else 100-end['cleared'])>=k*9//14
                    for k in [14,28,42]) for j in range(118) if j<len(moves)))

    def test_exact_clock(self):
        # At 158 there is still a possible dig. At 159 none may remain.
        o=dict(hold='T',current='T',next=list('IOJSZ'),locked=158,remaining=1)
        self.assertFalse(excluded(dict(observation=o,mask=64)))
        self.assertTrue(excluded(dict(observation=dict(o,locked=159),mask=64)))
        self.assertTrue(excluded(dict(observation=dict(o,remaining=2),mask=64)))
        # A finish at 160 must still be 99 at the research deadline.
        moves=[dict(observation=dict(remaining=100-min(t,99))) for t in range(160)]
        self.assertEqual(int(progress(moves,dict(pieces=160,cleared=100))[-1]),99)
        self.assertEqual(int(progress(moves[:-1],dict(pieces=159,cleared=100))[-1]),100)

    def test_sessions(self):
        records={(r['arm'],r['i']):r for r in rows('paired.csv')}
        for r in rows('sessions.csv'):
            ref=records[r['arm'],r['i']]
            self.assertEqual(int(r['session']),int(r['i'])//int(r['cap']))
            self.assertLessEqual(int(r['locks']),159)
            self.assertEqual(int(r['hit']),int(r['reason']=='finish'))
            if r['reason']=='bound':
                self.assertEqual(int(r['locks']),int(ref['bound159']))
            if r['reason']=='finish':
                self.assertEqual(ref['hit'],'1')

    def test_ablation(self):
        first={r['i']:r for r in rows('forks.csv')}
        cases=rows('roots.csv')
        self.assertEqual(len(cases)+len(read(D/'roots.json')['excluded']),N)
        self.assertEqual(len({r['i'] for r in cases}),len(cases))
        for r in cases:
            self.assertEqual(r['locked'],first[r['i']]['locked'])
            for a in ('wide','forced','carry'):
                self.assertTrue(np.all(np.diff([0]+[int(r[a+str(n)]) for n in (14,28,42)])<=14))
                self.assertTrue(np.all(np.diff([0]+[int(r[a+str(n)]) for n in (14,28,42)])>=0))

    @unittest.skipUnless(os.getenv('CARRY_DECIDE'),'set CARRY_DECIDE to verify RPC')
    def test_rpc(self):
        with ZipFile(D/'games.zip') as z:
            for a in ARMS:
                *moves,end=map(json.loads,gzip.decompress(z.read(name(0,a))).splitlines())
                o=moves[0]['observation']
                invalid=[dict(o,seed='0'),dict(o,mask=3),dict(o,spawned=9),dict(o,deadline=[]),
                         dict(o,next=o['next']+['Z']),dict(o,next=o['next'][:-1])]
                order=[0,14,47,100,0,35,47,157]
                payload=''.join(json.dumps(x)+'\n' for x in invalid+[moves[i]['observation'] for i in order])
                got=list(map(json.loads,subprocess.check_output([os.environ['CARRY_DECIDE'],'--strategy',a],
                    input=payload,text=True).splitlines()))
                self.assertEqual([v['action'] for v in got[:len(invalid)]],['error']*len(invalid))
                self.assertEqual(got[len(invalid):],[moves[i]['decision'] for i in order])


if __name__=='__main__':
    unittest.main()
