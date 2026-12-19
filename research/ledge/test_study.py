"""Integrity checks on the two independent corpora and the prospective reports."""
import csv
from collections import Counter
import gzip
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

from draw import ARMS,HERE,N,ORDERS,jobs,name

DATA=HERE/'results'
DEV=HERE/'development'


def read(file):
    return json.loads(file.read_bytes())


def rows(file):
    with file.open() as f:
        return list(csv.DictReader(f))


class Archive(unittest.TestCase):
    def test_assignment(self):
        manifest=read(DATA/'draw.json')
        self.assertEqual(manifest['freeze'],'6ca7ffee38b5133fa60c808872e3f56ebf2c4f12')
        self.assertEqual(len(set(manifest['seeds'])),N)
        self.assertEqual(len(set(manifest['binaries'].values())),3)
        self.assertEqual(Counter(ORDERS[i%6] for i in range(N)),Counter(dict.fromkeys(ORDERS,N//6)))
        self.assertEqual(len(list(jobs())),N*len(ARMS))
        for f in ['results','wide']:
            self.assertTrue(set(manifest['seeds']).isdisjoint(read(HERE.parent/'reach'/f/'draw.json')['seeds']))

    def test_every_game(self):
        games=DATA/'games.zip'
        self.assertEqual(sha256(games.read_bytes()).hexdigest(),read(DATA/'physics.json')['games_sha256'])
        seeds=read(DATA/'draw.json')['seeds']
        pair={(int(r['i']),r['arm']):r for r in rows(DATA/'paired.csv')}
        self.assertEqual(set(pair),set(jobs()))
        with ZipFile(games) as z:
            self.assertEqual(len(z.namelist()),2*len(pair))
            for i,a in jobs():
                lines=gzip.decompress(z.read(name(i,a))).splitlines()
                end=json.loads(lines[-1])
                r=pair[i,a]
                self.assertEqual((end['seed'],end['strategy'],end['pieces']),(seeds[i],'wide',int(r['pieces'])))
                self.assertEqual(int(r['hit']),int(end['status']=='finish' and end['pieces']<=161))
                self.assertEqual(int(r['penalty']),end['pieces'] if end['status']=='finish' else 241)
                if end['pieces']>161:
                    self.assertEqual(int(r['digs']),100-json.loads(lines[161])['observation']['remaining'])
        self.assertEqual(sum(int(r['pieces']) for r in pair.values()),read(DATA/'physics.json')['counts']['locks'])

    def test_sessions(self):
        table=rows(DATA/'sessions.csv')
        summary=read(DATA/'summary.json')
        for a in ARMS:
            for cap in [2,3]:
                for budget in [65,100]:
                    q=[r for r in table if r['arm']==a and int(r['cap'])==cap and int(r['budget'])==budget]
                    expected=summary[a]['windows'][f'{cap}-{budget}']
                    self.assertEqual(len(q),expected['starts'])
                    self.assertEqual(sum(int(r['hit']) for r in q),expected['hits'])
                    self.assertEqual({int(r['session']) for r in q},set(range(N//cap)))
                    self.assertTrue(all(int(r['session'])==int(r['i'])//cap for r in q))

    def test_ledge_through_target(self):
        with ZipFile(DATA/'games.zip') as archive:
            for i in range(N):
                def prefix(arm):
                    lines=gzip.decompress(archive.read(name(i,arm))).splitlines()
                    return [(m['observation'],m['decision']) for m in map(json.loads,lines[:161])]
                self.assertEqual(prefix('v2'),prefix('ledge'))

    def test_geometry(self):
        for path in ['stress','extra']:
            r=read(DEV/(path+'.json'))
            self.assertEqual(r['pairs'],350000)
            self.assertEqual(r['fp'],[0,0])
            self.assertEqual(r['missed'],[sum(r['recovered']),0])
        self.assertEqual(read(DEV/'stress.json')['missed'][0],35656)

    def test_horizons(self):
        early=read(DATA/'forks.json')
        full=read(DATA/'horizon.json')
        self.assertEqual(len(full),3)
        for e,f in zip(early,full,strict=True):
            self.assertEqual((e['i'],e['t']),(f['i'],f['locked']))
            self.assertEqual(e['mean'],f['after20']['mean'])
            self.assertEqual(sum(f['after161'][k] for k in ('wins','ties','losses')),32)
            for x in f['counts'].values():
                self.assertEqual(x['v2']-x['v0'],x['gained']-x['lost'])

    def test_witness(self):
        samples=read(DEV/'witness.json')
        self.assertEqual([s['locked'] for s in samples],[129,131,133])
        for s in samples:
            self.assertEqual(s['flux']['original'][0],[159,100])
            for policy in ('flux','wide'):
                row=s[policy]
                self.assertEqual(row['both']+row['lost'],row['flux_first']['hits'])
                self.assertEqual(row['both']+row['gained'],row['wide_first']['hits'])
                self.assertLessEqual(row['both']+row['lost']+row['gained'],64)

    def test_historical_failure(self):
        r=read(DEV/'review.json')
        self.assertEqual(r['neon40']['completed']['both'],39)
        self.assertEqual(r['witnesses']['topout']['v0']['status'],'topout')
        self.assertEqual(r['witnesses']['topout']['v2']['status'],'finish')
        for a in ARMS:
            self.assertEqual([r['witnesses'][s][a]['locks'] for s in ['flux','wide','pivot']],[159,166,167])


if __name__=='__main__':
    unittest.main()
