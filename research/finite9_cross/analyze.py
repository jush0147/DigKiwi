"""Use paired contrasts per entrance. Never pool the forks as independent starts."""
from collections import Counter
from functools import lru_cache
import gzip
import json
from random import Random
from statistics import mean
from trial import DATA, ARMS, validate


def rows():
    out=[]
    for lo in range(0,24,4):
        path=DATA/f'batch{lo}.jsonl.gz'
        if not path.exists():
            break
        with gzip.open(path) as f:
            for line in f:
                row=json.loads(line)
                assert row['i']==len(out)
                validate(row)
                out.append(row)
    assert out and len(out)%4==0
    return out


def contrast(lengths):
    ss,sc,cs,cc = [lengths[a] for a in ARMS]
    return dict(I=cc-sc-cs+ss, native=cc-ss, under_S=cs-ss, under_C=cc-sc,
                after_S=sc-ss, after_C=cc-cs)


def sign(x):
    return (x>0)-(x<0)


def direction(z):
    return sign(z['under_S']),sign(z['under_C'])


def average(items):
    return {k:mean(x[k] for x in items) for k in items[0]}


@lru_cache(maxsize=8)
def draws(n):
    rng=Random(14627)
    return [tuple(rng.choices(range(n),k=n)) for _ in range(10000)]


def describe(xs):
    if not xs:
        return None
    n=len(xs)
    boot=sorted(sum(xs[j] for j in draw)/n for draw in draws(n))
    return dict(n=n,mean=mean(xs),ci=[boot[249],boot[9749]],
                signs=[sum(sign(x)==k for x in xs) for k in (-1,0,1)])


def metrics(g, w, a):
    # Common moves were physically identical. Attribute the prefix search
    # to the policy proposing the first distinct move, not to cache misses.
    prefix=g['prefix']
    suffix=w[a]['turns'] if w else []
    ts=prefix+suffix
    ids=[p[int(a[0]=='C')] for p in g['proposals'][:len(prefix)]]+[t['id'] for t in suffix]
    logs=[g['decisions'][i] for i in ids]
    return dict(locks=len(ts), low=int(len(ts)<=13),
                skims=sum(t['lines']-t['dug'] for t in ts), cells=ts[-1]['cells'],
                decision_cpu=sum(t['cpu_ns'] for t in logs)/1e9,
                placements=sum(p['placement_simulations'] for t in logs for p in t['search']['phases']),
                mlp=sum(p['mlp_evals'] for t in logs for p in t['search']['phases']))


def assess(records):
    per=[]
    games={a:[] for a in ARMS}
    for r in records:
        g=r['game']
        effects=[]
        costs=[]
        # No disagreement: common result has unit source weight, no synthetic wins.
        for w in g['worlds'] or [None]:
            ms={a:metrics(g,w,a) for a in ARMS}
            for a in ARMS:
                games[a].append(ms[a])
            costs.append({a:ms[a]['locks'] for a in ARMS})
            effects.append(contrast(costs[-1]))
        z=average(effects)
        first=average(effects[:2])
        second=average(effects[2:]) if len(effects)>2 else z
        j=len(g['prefix'])
        rem=9-sum(t['dug'] for t in g['prefix'])
        per.append(dict(i=r['i'],prefix=j,remaining=rem,costs=costs,effects=effects,
                        mean=z, first=first, second=second))
    out=dict(sources=len(per), no_split=sum(not p['remaining'] for p in per),
             split_at=Counter(p['remaining'] for p in per),
             split_locks=Counter(p['prefix']+1 for p in per if p['remaining']),
             peak_kib=max(r['game']['rss'] for r in records),
             evaluated=sum(len(r['game']['decisions']) for r in records))
    for a in ARMS:
        ms=games[a]
        out[a]=dict(completed=len(ms),low=sum(x['low'] for x in ms),
                    distribution=Counter(x['locks'] for x in ms),
                    mean=average([average([metrics(r['game'],w,a) for w in r['game']['worlds'] or [None]])
                                  for r in records]))
    for label in ['mean','first','second']:
        out[label]={key:describe([p[label][key] for p in per]) for key in per[0]['mean']}
    for name,dirs in [('matched',(1,-1)), ('reverse',(-1,1))]:
        for label in ('first','second','mean'):
            out[name+'_'+label]=[p['i'] for p in per if direction(p[label])==dirs]
        out[name+'_repeated']=[p['i'] for p in per if direction(p['first'])==direction(p['second'])==dirs]
    for s,tag in [(-1,'negative'),(1,'positive'),(0,'zero')]:
        select=[p for p in per if sign(p['first']['I'])==s]
        out[tag]=dict(ids=[p['i'] for p in select],
                      first=describe([p['first']['I'] for p in select]),
                      second=describe([p['second']['I'] for p in select]))
    out['per_source']=per
    return out


if __name__=='__main__':
    print(json.dumps(assess(rows()),indent=2))
