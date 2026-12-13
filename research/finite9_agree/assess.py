"""Count uncached decision costs separately from actual batch CPU."""
from collections import Counter
from statistics import mean
import gzip
import json
from random import Random
from evaluate import ARMS, DATA, policy, validate


def load():
    rows=[]
    fit=policy()
    for path in sorted(DATA.glob('test*.jsonl.gz'),key=lambda p:int(p.name.split('.')[0][4:])):
        with gzip.open(path) as f:
            for line in f:
                row=json.loads(line)
                assert row['i']==len(rows)
                validate(row,fit)
                rows.append(row)
    assert rows and len(rows)%4==0
    seen={r['seed'] for r in json.loads((DATA/'train.json').read_text())}
    assert not any(r['request']['seed'] in seen for r in rows)
    return rows


def describe(g,a):
    ts=g['arms'][a]['turns']
    logs=g['decisions']
    ids=[j for t in ts for j in t['proposals'] or [t['id']]]
    comps=[g['comparisons'][t['comparison']] for t in ts if t['comparison'] is not None]
    cpu=sum(logs[j]['cpu_ns'] for j in ids)+sum(m['cpu_ns'] for m in comps)
    phases=[p for j in ids for p in logs[j]['search']['phases']]
    extra=sum(m[k]['expanded'] for m in comps for k in ('s','c'))
    t4=next(i for i,t in enumerate(ts) if logs[t['id']]['before']['garbage']==4)
    return dict(locks=len(ts),low=int(len(ts)<=13), skims=sum(t['lines']-t['dug'] for t in ts),
                cells=ts[-1]['cells'],to4=t4,from4=len(ts)-t4,
                calls=len(ids), comparisons=len(comps),changes=sum(t['choose_c'] for t in comps),
                first_change=next((i+1 for i,t in enumerate(ts)
                    if t['comparison'] is not None and g['comparisons'][t['comparison']]['choose_c']),0),
                cpu=cpu/1e9,placements=extra+sum(p['placement_simulations'] for p in phases),
                mlp=sum(p['mlp_evals'] for p in phases), compare_nodes=extra,
                compare_cpu=sum(m['cpu_ns'] for m in comps)/1e9)


def difference(v):
    rng=Random(14927)
    n=len(v)
    sims=sorted(sum(rng.choices(v,k=n))/n for _ in range(10000))
    return dict(n=n,mean=mean(v),ci=[sims[249],sims[9749]], negative=sum(d<0 for d in v),
                tied=v.count(0),positive=sum(d>0 for d in v),values=v)


def report(rows):
    result=dict(n=len(rows),peak_kib=max(r['game']['rss'] for r in rows))
    arms={a:[describe(r['game'],a) for r in rows] for a in ARMS}
    for a,ms in arms.items():
        avg={k:mean(m[k] for m in ms) for k in ms[0] if k!='first_change'}
        result[a]=dict(mean=avg, lengths=[m['locks'] for m in ms],
                       distribution=Counter(m['locks'] for m in ms),
                       low=sum(m['low'] for m in ms), ms_lock=1000*avg['cpu']/avg['locks'],
                       choices=sum(m['comparisons'] for m in ms),
                       replacements=sum(m['changes'] for m in ms),
                       replaced_games=sum(m['changes']>0 for m in ms),
                       first_changes=[m['first_change'] for m in ms])
    for a,b in [('repeat','S'),('once','S'),('repeat','once'),('C','S')]:
        result[a+'-'+b]={m:difference([x[m]-y[m] for x,y in zip(arms[a],arms[b])])
                         for m in ('locks','low')}
    return result


if __name__=='__main__':
    print(json.dumps(report(load()),indent=2))
