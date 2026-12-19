"""Post hoc timing of the first divergence relative to public failure proofs."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from zipfile import ZipFile


def run(folder):
    with (folder/'paired.csv').open() as f:
        rows={(int(r['i']),r['arm']):r for r in csv.DictReader(f)}
    with (folder/'differences.csv').open() as f:
        changes=[r for r in csv.DictReader(f) if r['first_locked']!='']
    with ZipFile(folder/'games.zip') as z:
        for r in changes:
            i,t=int(r['i']),int(r['first_locked'])
            arms=[r['control'],r['candidate']]
            paths=[list(map(json.loads,gzip.decompress(z.read(f'{i:03}-{a}.jsonl.gz')).splitlines()))[:-1]
                   for a in arms]
            assert paths[0][t]['observation']==paths[1][t]['observation']
            assert paths[0][t]['decision']['inputs']!=paths[1][t]['decision']['inputs']
            if t<161:
                assert min(t+1,int(rows[i,arms[0]]['gate']))==min(t+1,int(rows[i,arms[1]]['gate']))
            live=all(t<int(rows[i,a]['gate']) for a in arms)
            same=[j-t for j,(x,y) in enumerate(zip(*paths)) if j>t and x['observation']==y['observation']]
            r.update(live=int(live),control_gate=rows[i,arms[0]]['gate'],
                     candidate_gate=rows[i,arms[1]]['gate'],first_reunion=min(same,default=None))
    with (folder/'routes.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=changes[0],lineterminator='\n')
        w.writeheader()
        w.writerows(changes)
    print(Counter((r['candidate'],r['live']) for r in changes))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    run(**vars(p.parse_args()))
