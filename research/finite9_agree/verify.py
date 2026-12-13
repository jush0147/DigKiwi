"""Check association of public observations and feature computations during play."""
import json
import gzip
from evaluate import cross, DATA, ARMS
from train import features


def canonical(g,a):
    rows=[]
    for t in g['arms'][a]['turns']:
        d=g['decisions'][t['id']]
        cmp=g['comparisons'][t['comparison']] if t['comparison'] is not None else None
        rows.append((d['before'],d['placement'],d['trace'],d['nodes'],t['inputs'],
                    t['after_empty_hold'],t['dug'],t['lines'],t['cells'],
                    None if not cmp else [cmp[k] for k in ('s','c','delta','choose_c')]))
    return rows


def check():
    with gzip.open(DATA/'test0.jsonl.gz') as f:
        row=json.loads(next(f))
    g=row['game']
    pairs=[]
    for m in g['comparisons']:
        s,c=(g['decisions'][idx] for idx in m['ids'])
        pairs.append(dict(obs=s['before'],moves=[s['placement'],c['placement']]))
    expected=[[m['s'],m['c']] for m in g['comparisons']]
    assert pairs and features(pairs)==expected
    print('matched public-only feature export',len(pairs),flush=True)
    again=cross.call(dict(row['request'],no_cache=True))
    for a in ARMS:
        assert canonical(g,a)==canonical(again,a)
        assert g['arms'][a]['exit']==again['arms'][a]['exit']
        assert g['arms'][a]['live_exit']==again['arms'][a]['live_exit']
        print('cache disabled replay',a,'ok',flush=True)


if __name__=='__main__':
    check()
