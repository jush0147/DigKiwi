"""Integrity tests on frozen policies, matched development labels and unconditional assignments."""
import csv
import gzip
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

from draw import N,HERE,ARMS,jobs,name

D=HERE/'results'
E=HERE/'development'


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def load(path):
    return json.loads(path.read_bytes())


class Evidence(unittest.TestCase):
    def test_draw(self):
        d=load(D/'draw.json')
        self.assertEqual(d['freeze'],'267987298a94fbe63555d98aa8a22c0d31e8b910')
        self.assertEqual(N,len(set(d['seeds'])))
        self.assertEqual(d['sizes'],{'wide':96,'convert':96})
        self.assertEqual(len(set(jobs())),192)
        for study in ('ledge','reach','tail_value','cpu_slack','pivotal'):
            old=load(HERE.parent/study/'results/draw.json')
            self.assertTrue(set(d['seeds']).isdisjoint(old['seeds']))

    def test_trace(self):
        cases=rows(D/'paired.csv')
        lookup={(int(r['i']),r['arm']):r for r in cases}
        self.assertEqual(len(cases),192)
        self.assertEqual(set(lookup),set(jobs()))
        seeds=load(D/'draw.json')['seeds']
        physics=load(D/'physics.json')
        self.assertEqual(sha256((D/'games.zip').read_bytes()).hexdigest(),physics['games_sha256'])
        with ZipFile(D/'games.zip') as z:
            self.assertEqual(len(z.namelist()),384)
            for i,a in jobs():
                lines=gzip.decompress(z.read(name(i,a))).splitlines()
                end=json.loads(lines[-1])
                r=lookup[i,a]
                self.assertEqual((end['strategy'],end['seed'],end['pieces']),(a,seeds[i],int(r['pieces'])))
                self.assertEqual(int(r['hit']),int(end['status']=='finish' and end['pieces']<=161))
                digs=100-json.loads(lines[161])['observation']['remaining'] if end['pieces']>161 else end['cleared']
                self.assertEqual(int(r['digs']),digs)
                self.assertEqual(int(r['penalty']),end['pieces'] if end['status']=='finish' else 241)
        for f in ['physics','extended']:
            counts=load(D/(f+'.json'))['counts']
            self.assertEqual((counts['mismatches'],counts['ignored_inputs']),(0,0))

    def test_windows(self):
        games=rows(D/'sessions.csv')
        for a in ARMS:
            for cap in [2,3]:
                for ms in [65,100]:
                    x=[m for m in games if m['arm']==a and int(m['cap'])==cap and int(m['budget'])==ms]
                    ref=load(D/'summary.json')[a]['windows'][f'{cap}-{ms}']
                    self.assertEqual({int(m['session']) for m in x},set(range(N//cap)))
                    self.assertEqual(len(x),ref['starts'])
                    self.assertEqual(sum(int(m['hit']) for m in x),ref['hits'])
                    self.assertTrue(all(int(m['i'])//cap==int(m['session']) for m in x))

    def test_selection(self):
        routes=rows(D/'routes.csv')
        selected=[r for r in routes if r['live']=='1']
        self.assertTrue(all(12<=int(r['first_locked'])<120 for r in routes))
        summary=load(D/'effect.json')
        self.assertEqual(len(selected),summary['selected'])
        if selected:
            self.assertEqual(len(selected)*3,summary['synthetic']['pairs'])
            self.assertEqual(len(selected),summary['synthetic']['openings'])
            self.assertEqual(len(selected),summary['actual']['pairs'])
            self.assertEqual({r['i'] for r in selected},{r['i'] for r in rows(D/'selected.csv')})

    def test_development(self):
        signals=list(map(json.loads,gzip.open(E/'signals.jsonl.gz')))
        records=rows(E/'pairs.csv')
        self.assertEqual((len(records),len({r['i'] for r in records})),(479,316))
        for s,r in zip(signals,records,strict=True):
            self.assertEqual(int(r['convert']),int(min(s[6:])>1000 and s[2]+2*s[3]>=-50000))
        self.assertEqual(sum(int(r['convert']) for r in records),100)
        for study in ['pivotal','cpu_slack']:
            old=load(HERE.parent/study/'results/draw.json')
            self.assertTrue(set(old['seeds']).isdisjoint(load(HERE.parent/'tail_value/results/draw.json')['seeds']))


if __name__=='__main__':
    unittest.main()
