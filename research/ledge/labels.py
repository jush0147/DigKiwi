"""Retrospective 14-lock Wide re-labelling on matched historical states."""
import argparse
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'reach'))
from probe import calls,save


def run(out,v0,v2,host):
    states=[]
    histories=[]
    with ZipFile(HERE.parent/'pivotal/results/games.zip') as z:
        for i in range(180):
            raw=gzip.decompress(z.read(f'{i:03}-wide.jsonl.gz'))
            *turns,end=map(json.loads,raw.splitlines())
            histories.append((turns,end))
            for t in range(6+i%2,137,2):
                o=turns[t]['observation']
                if o['hold'] is not None and o['remaining']>14:
                    states.append((i,t,o))
    obs=[o for _,_,o in states]
    old,new=[calls(b,obs) for b in (v0,v2)]
    shifted=set()
    jobs=[]
    rows=[]
    for (i,t,o),a,b in zip(states,old,new,strict=True):
        fixed=t==100+i%2
        selected=a is not None and b is not None and a!=b and i not in shifted
        if selected:
            shifted.add(i)
        if not (fixed or selected):
            continue
        turns,end=histories[i]
        keys=[x['decision']['inputs'] for x in turns[:t+14]]
        jobs.append(dict(seed=end['seed'],prefix=keys[:t],legacy=keys[t:],observed=o))
        y=o['remaining']-turns[t+14]['observation']['remaining']
        rows.append(dict(i=i,t=t,fixed=int(fixed),first_shift=int(selected),old_label=y))
    for row,(first,gain) in zip(rows,calls(host,jobs),strict=True):
        row.update(first_action_change=first,new_label=gain,delta=gain-row['old_label'])
        assert first is not None or not row['delta']
    save(rows,out/'labels.csv')
    summary={}
    for flag in ['fixed','first_shift']:
        part=[r for r in rows if r[flag]]
        diff=np.array([r['delta'] for r in part])
        summary[flag]=dict(n=len(part),actions=sum(r['first_action_change'] is not None for r in part),
                           changed=int((diff!=0).sum()),mean=float(diff.mean()),
                           better=int((diff>0).sum()),worse=int((diff<0).sum()),
                           min=int(diff.min()),max=int(diff.max()),
                           swapped9=sum((r['old_label']>=9)!=(r['new_label']>=9) for r in part))
    assert summary['fixed']['n']==180
    (out/'labels.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('out','v0','v2','host'):
        p.add_argument(key,type=Path)
    run(**vars(p.parse_args()))
