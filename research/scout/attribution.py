"""How frequently does a public short-horizon tie signal a duplicate route?"""
import argparse
import csv
import gzip
import json
import numpy as np
from pathlib import Path
from zipfile import ZipFile
from collect import HERE,lines,rpc,store
from fit import choose,features,CUT


def describe(rows):
    return dict(n=len(rows),rejoined7=sum(r['by7'] for r in rows),
                rejoined20=sum(r['by20'] for r in rows),
                improved=sum(r['b']>r['a'] for r in rows),worse=sum(r['b']<r['a'] for r in rows),
                gained12=sum(r['a']<12<=r['b'] for r in rows),lost12=sum(r['b']<12<=r['a'] for r in rows),
                source_mask={k:sum(r['source']==k for r in rows) for k in range(1,8)})


def analyze(folder,study,probe):
    w=np.array(json.loads((study/'fit.json').read_bytes())['coef'])
    groups={k:[] for k in ['study','transfer','trial_first']}
    def add(k,r):
        selection=choose(r,w,'scout',7)
        for j,((src,keys,v),m) in enumerate(zip(r['offers'][1:],r['results'],strict=True),1):
            if k=='trial_first' and j!=selection:
                continue
            assert v is not None
            groups[k].append(dict(i=r['i'],study=r['study'],locked=r['t'],source=src,
                 tie=not any(v[4:7]),selected=j==selection,by7=(m['reunion'] or 999)<=7,
                 by20=(m['reunion'] or 999)<=20,a=r['wide'],b=m['digs']))
        return selection
    for r in lines(study/'branches.jsonl.gz'):
        add('transfer' if r['study']=='sprint3' else 'study',r)
    with (folder/'interventions.csv').open() as f:
        cases=list(csv.DictReader(f))
    file=folder/'first_offers.jsonl.gz'
    offers=[]
    with ZipFile(folder/'games.zip') as z:
        inputs=[]
        for c in cases:
            i,t=int(c['i']),int(c['locked'])
            def read(arm):
                return json.loads(gzip.decompress(z.read(f'{i:03}-{arm}.jsonl.gz')).splitlines()[t])
            a,b=read('wide'),read('scout')
            assert a['observation']==b['observation']
            inputs.append((a,b))
    if probe:
        with rpc([probe]) as ask:
            offers=[ask(a['observation']) for a,_ in inputs]
        store(file,offers)
    else:
        offers=lines(file)
    for c,(a,b),(play,pool) in zip(cases,inputs,offers,strict=True):
        assert pool[0][1]==a['decision']['inputs'] and play==b['decision']
        r=dict(i=int(c['i']),study='trial',t=int(c['locked']),wide=int(c['wide20']),offers=pool,
               results=[dict(reunion=int(c['reunion']) if c['reunion'] else None,digs=int(c['single20']))]*(len(pool)-1))
        j=add('trial_first',r)
        assert j and pool[j][1]==play['inputs'] and features(pool[j][2])@w>CUT
    out={}
    for k,rows in groups.items():
        out[k]={}
        for tag,subset in [('all',rows),('selected',[r for r in rows if r['selected']])]:
            out[k][tag]=dict(total=describe(subset),tie=describe([r for r in subset if r['tie']]),
                            different=describe([r for r in subset if not r['tie']]))
    (folder/'attribution.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out['trial_first']['all'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--study',type=Path,default=HERE/'development')
    p.add_argument('--probe',type=Path)
    analyze(**vars(p.parse_args()))
