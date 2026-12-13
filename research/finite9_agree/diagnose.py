"""Retrospective diagnostics, no threshold or coefficient changes."""
from collections import Counter
import json
import numpy as np
from assess import describe, load
from evaluate import DATA,policy


def diag_train():
    rows=json.loads((DATA/'train.json').read_text())
    fit=json.loads((DATA/'fit.json').read_text())
    w=fit['weights']
    labeled=[r for r in rows if r.get('y') is not None]
    out={}
    for name,tests in [('agreement',labeled),
                       ('excluded',[r for r in rows if r['split'] and r['y'] is None]),
                       ('all_split',[r for r in rows if r['split']])]:
        swaps=[]
        for r in tests:
            key=str(r['seed'])
            pred=fit['loo_by_seed'].get(key,sum(x*v for x,v in zip(w,r['diff'])))
            if pred<=-fit['threshold']:
                swaps.append(r)
        out[name]=dict(n=len(tests),switches=len(swaps),
            screen_deltas=[r['full'][0] for r in swaps],
            cover_deltas=[r['full'][1] for r in swaps],
            screen_effect=sum(r['full'][0] for r in swaps)/len(tests),
            cover_effect=sum(r['full'][1] for r in swaps)/len(tests))
    # Compare the raw sampled mean on precisely the same subset.
    out['raw_mean_correct']=sum(r['diff'][-1]*r['y']>0 for r in labeled)
    out['raw_mean_ties']=sum(r['diff'][-1]==0 for r in labeled)
    out['only_C_correct']=sum(r['y']<0 for r in labeled)
    return out


def diagnostic(rows):
    fit=policy()
    out={}
    for a in ['once','repeat']:
        sample=[]
        for row in rows:
            g=row['game']
            ds=g['decisions']
            ts=g['arms'][a]['turns']
            tests=[]
            for k,t in enumerate(ts):
                if t['comparison'] is None: continue
                m=g['comparisons'][t['comparison']]
                s,c=m['ids']
                diff=[b-a for a,b in zip(m['s']['x'],m['c']['x'])]
                tests.append(dict(lock=k+1, rem=ds[s]['before']['garbage'],pick=m['choose_c'],
                    prediction=m['delta'], raw_delta=diff[5],
                    contribution=[x*w for x,w in zip(diff,fit['weights'])],
                    same_piece=ds[s]['placement']['piece']==ds[c]['placement']['piece'],
                    known_S=m['s']['x'][3]<0,known_C=m['c']['x'][3]<0))
            base=describe(g,'S')
            arm=describe(g,a)
            change={k:arm[k]-base[k] for k in ('locks','skims','cells','to4','from4')}
            assert 4*change['locks']==10*change['skims']+change['cells']
            sample.append(dict(i=row['i'],stage=row['request']['stage'],steps=tests,
                               delta=change['locks'],change=change))
        steps=[t for r in sample for t in r['steps']]
        picked=[t for t in steps if t['pick']]
        changed=[r for r in sample if any(t['pick'] for t in r['steps'])]
        out[a]=dict(steps=len(steps), picked=len(picked), replaced_by_rem=Counter(t['rem'] for t in picked),
            same_piece=sum(t['same_piece'] for t in picked),
            known_S_only_changed=sum(t['known_S'] and not t['known_C'] for t in picked),
            raw_disagrees=sum((t['raw_delta']<=-fit['threshold'])!=t['pick'] for t in steps),
            swapped_delta=[r['delta'] for r in changed],
            multi=[r['i'] for r in sample if sum(t['pick'] for t in r['steps'])>1],
            feature_abs_mean=np.mean(np.abs([t['contribution'] for t in steps]),axis=0).tolist() if steps else [],
            per_source=sample)
    return out


if __name__=='__main__':
    print(json.dumps(dict(dev=diag_train(),held=diagnostic(load())),indent=2))
