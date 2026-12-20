"""Exploratory session bounds for a fixed player. No new policy selection."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta
from reserve import PPS,LAWS,blocks,law,steps,tables


def fourth(groups):
    # 180 s, four starts, 10 s setup, no contact aborts. Three full attempts
    # are guaranteed. F conditions only on failure of those three attempts.
    n=len(groups)
    k=int((groups[:,:3].sum(1)+159<=steps(180-4*10)).sum())
    lower=beta.ppf(.05,k,n-k+1) if k else 0.
    return dict(n=n,k=k,prob=k/n,lower95=lower,ratio=4/(3+k/n),ratio_upper95=4/(3+lower))


def opportunities(groups,speed,fee,deadline,length=159):
    # Rare-hit limit with length fixed. The previous failures cost only their
    # recorded proof times. Do not use a successful future to choose a stop.
    before=groups.cumsum(1)-groups
    room=(deadline-fee*np.arange(1,groups.shape[1]+1))*speed
    return ((before+length)<=room+1e-8).sum(1)


def prices(groups):
    rng=np.random.default_rng(198)
    boot=rng.integers(len(groups),size=(10000,len(groups)))
    def calc(a,b):
        return dict(mean=float(b.mean()),relative_to_reference=float(a.mean()/b.mean()),
                    ratio_ci95=np.quantile(a[boot].sum(1)/b[boot].sum(1),[.025,.975]).tolist())
    out={}
    for length in (159,155):
        a=opportunities(groups,PPS,10,180,length)
        row={}
        for pps in (4.,3.7,3.5,3.25,3.,2.5,2.):
            row[str(pps)]=calc(a,opportunities(groups,pps,10,180,length))
        out[str(length)]=row
    return out


def stress(groups,digs):
    target=159
    fixed=tables(target,100,180,4,10)
    counts=Counter()
    for row in groups:
        for j in range(4):
            left=180-10*(j+1)-row[:j].sum()/PPS
            for t in range(6,151,6):
                if all(tb.stop(t,digs[t],left-t/PPS,3-j) for tb in fixed):
                    counts[t]+=1
                    break
            else:
                assert left*PPS>=159-1e-8
                counts['pass']+=1
    return dict(exits=counts,at150=digs[150],needed=100-digs[150],
                last_max={k:int(np.flatnonzero(law(blocks(target)[-1],k))[-1]) for k in LAWS})


def run(folder,dev):
    with (folder/'paired.csv').open() as f:
        records=list(csv.DictReader(f))
    assert all(int(r['pieces'])>159 and r['guard']==r['pieces'] for r in records)
    base,combo=[np.array([int(r[k]) for r in records]).reshape(-1,4) for k in ('base','combo')]
    d=json.loads((dev/'flux.json').read_bytes())['digs']
    # Use the preceding Reserve exits, including early vetoes. Replacing
    # the current trajectory cannot change any earlier cost.
    with (folder/'sessions.csv').open() as f:
        exits=[r for r in csv.DictReader(f) if
               [r[k] for k in ('target','goal','seconds','cap','loaded','policy')]
               ==['159','100','180','4','0','reserve']]
    assert [int(r['i']) for r in exits]==list(range(len(records)))
    costs=np.array([int(r['locks']) for r in exits]).reshape(-1,4)
    out=dict(base=fourth(base),combo=fourth(combo),sensitivity=prices(combo),stress=stress(costs,d))
    assert out['stress']['exits']['pass']==json.loads((folder/'witness.json').read_bytes())['180/4']['reserve']['hit']
    (folder/'headroom.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('dev',type=Path)
    run(**vars(p.parse_args()))
