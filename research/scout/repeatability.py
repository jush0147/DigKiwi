"""Selected historical offers versus alternatives on separately generated futures."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import numpy as np
from collect import lines
from fit import choose,utility,features,CUT


def delta(items):
    out=Counter(n=0,won=0,lost=0,flat=0,digs=0,utility=0,gain12=0,loss12=0,gain13=0,loss13=0)
    for a,b in items:
        out['n']+=1
        out['won' if b>a else 'lost' if b<a else 'flat']+=1
        out['digs']+=b-a
        out['utility']+=utility(b)-utility(a)
        for threshold in (12,13):
            out['gain'+str(threshold)]+=int(a<threshold<=b)
            out['loss'+str(threshold)]+=int(b<threshold<=a)
    return dict(out)


def report(folder):
    data=lines(folder/'resampled.jsonl.gz')
    samples={tuple(r['id']):r['replicates'] for r in data}
    assert len(samples)==len(data)==175
    weights=np.array(json.loads((folder/'fit.json').read_bytes())['coef'])
    offers=[]
    positions=[]
    for row in lines(folder/'branches.jsonl.gz'):
        if row['study']!='sprint3' or not row['results']:
            continue
        i,t=row['i'],row['t']
        scout=choose(row,weights,'scout',7)
        convert=choose(row,weights,'convert',1) if t>=12 else 0
        hindsight=choose(row,weights,'oracle',7)
        factual=row['wide']
        matrix=[]
        for j,((src,keys,v),res) in enumerate(zip(row['offers'][1:],row['results'],strict=True),1):
            futures=samples[i,t,j]
            assert len(futures)==2 and all(len(p)==2 for p in futures)
            assert all(len(path)==20 and not top for pair in futures for path,top in pair)
            root=[p[0][0] for p in futures]
            if j==1:
                baseline=root
            assert root==baseline
            extra=[p[1][0][-1] for p in futures]
            entry=dict(i=i,t=t,offer=j,source=src,margin=int(features(v)@weights)-CUT if v else None,
                       scout=int(j==scout),convert=int(j==convert),first=int(j==1),hindsight=int(j==hindsight),
                       reunion=res['reunion'],wide=factual,alternative=res['digs'],
                       base1=root[0][-1],alt1=extra[0],base2=root[1][-1],alt2=extra[1])
            offers.append(entry)
            matrix.append([res['digs'],*extra])
        positions.append(dict(i=i,t=t,baseline=[factual,*[x[-1] for x in baseline]],offers=matrix,
                              hindsight=hindsight,scout=scout,convert=convert))
    with (folder/'repeatability.csv').open('w',newline='') as f:
        dest=csv.DictWriter(f,fieldnames=list(offers[0]),lineterminator='\n')
        dest.writeheader()
        dest.writerows(offers)
    report=dict(positions=len(positions),alternatives=len(offers),starts=len({r['i'] for r in offers}))
    groups=dict(all=offers,first=[r for r in offers if r['first']],
                scout=[r for r in offers if r['scout']],convert=[r for r in offers if r['convert']],
                hindsight=[r for r in offers if r['hindsight']])
    for cut in (12,13):
        groups[f'original_gain{cut}']=[r for r in offers if r['hindsight'] and r['wide']<cut<=r['alternative']]
        groups[f'all_original_gain{cut}']=[r for r in offers if r['wide']<cut<=r['alternative']]
    for k,rows in groups.items():
        factual=delta((r['wide'],r['alternative']) for r in rows)
        unseen=delta((r[f'base{j}'],r[f'alt{j}']) for r in rows for j in (1,2))
        rejoined={t:sum(r['reunion'] is not None and r['reunion']<=t for r in rows) for t in [7,20]}
        report[k]=dict(factual=factual,rejoined=rejoined,unseen=unseen)
    # Do not combine gains on two different worlds as if they were attainable
    # by a single root. Each available event counts a position only once.
    for cut in (12,13):
        per_world=[]
        for p in positions:
            per_world.append([{j for j,v in enumerate(p['offers'],1) if a<cut<=v[w]}
                              for w,a in enumerate(p['baseline'])])
        report[f'available{cut}']=dict(by_world=[sum(bool(x[j]) for x in per_world) for j in range(3)],
             repeat_any=sum(bool(x[0]) and bool(x[1]|x[2]) for x in per_world),
             repeat_same=sum(bool(x[0]&(x[1]|x[2])) for x in per_world),
             repeat_same_both=sum(bool(x[0]&x[1]&x[2]) for x in per_world))
    for cut in [0,7,20]:
        rows=[r for r in offers if (r['reunion'] or 21)>cut]
        report[f'unmerged_after{cut}']=dict(n=len(rows),
            unseen=delta((r[f'base{j}'],r[f'alt{j}']) for r in rows for j in [1,2]))
    (folder/'repeatability.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    report(**vars(p.parse_args()))
