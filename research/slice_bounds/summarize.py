"""Recompute every statistic from the evidence, independent of the solver."""
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean
import sys

out = Path(sys.argv[1])
opus = list(csv.DictReader(open('data/opus.csv')))
base = [r['seed'] for r in opus[:64]]
assert len(set(base))==64 and len(opus)==65


def load(name):
    with (out/(name+'.csv')).open() as f:
        return {(r.pop('seed'),int(r.pop('d'))): {k:int(v) for k,v in r.items()}
                for r in csv.DictReader(f)}


def supply(src):
    return next(i for i in range(100,len(src)) if i+1-src[:i+1].count('O')>=100)


def stats(values):
    return dict(mean=mean(values),histogram=dict(sorted(Counter(values).items())))


def gains(a,b):
    return stats([x-y for x,y in zip(a,b,strict=True)])


def table(data,d,ids=base):
    return [data[i,d]['locks'] for i in ids]


names = ['free','terminal','area','reach','pair']
data = {name:load(name) for name in names}
srcs = {s:t for s,t,h in map(str.split,(out/'streams.txt').read_text().splitlines())}
assert all(supply(srcs[r['seed']])==int(r['LB0']) for r in opus)
baseline = {k:[int(r[k]) for r in opus[:64]] for k in ['LB0','LB1','flux_N']}
final = {name:table(data[name],100) for name in names[:-1]}
assert all(x<=y for x,y in zip(final['area'],baseline['flux_N']))
extra = load('extra')
es = [s.split() for s in (out/'extra.txt').read_text().splitlines()]
extra_area = table(extra,100,[s for s,t,h in es])
extra_bag = [supply(t) for s,t,h in es]
summary = {
    'opus64':{k:stats(v) for k,v in (baseline|final).items()},
    'area_minus_W1':gains(final['area'],baseline['LB1']),
    'area_minus_terminal':gains(final['area'],final['terminal']),
    'area_minus_max_of_free_and_supply':gains(final['area'],list(map(max,final['free'],baseline['LB0']))),
    'route_changes':sum(data['area'][i,d]['locks']!=data['reach'][i,d]['locks']
                        for i in base for d in range(1,101)),
    'cost':{},
    'prefix':{},
    'extra64':{'area':stats(extra_area),'supply':stats(extra_bag),'gain':gains(extra_area,extra_bag)},
    'controls':{}
}
for name,rows in data.items():
    n = 12 if name=='pair' else 100
    assert len(rows)==68*n
    assert max(r['locks'] for r in rows.values())<400
    group = [rows[i,d] for i in base for d in range(1,n+1)]
    summary['cost'][name] = {z:{'total':sum(r[z] for r in group),'peak':max(r[z] for r in group)}
                             for z in ['before','kept','after']}
    for i in [opus[-1]['seed'],'best100','alternating100','junction']:
        summary['controls'].setdefault(i,{})[name+str(n)] = rows[i,n]['locks']
for d in list(range(1,13))+[25,50,75,100]:
    group = {k:table(v,d) for k,v in data.items() if k!='pair' or d<=12}
    summary['prefix'][d] = {k:mean(v) for k,v in group.items()}
    if d<=12:
        summary['prefix'][d]['pair_minus_reach'] = gains(group['pair'],group['reach'])
for i,n in [('junction',115),('best100',115),('alternating100',272)]:
    assert data['reach'][i,100]['locks']==n
assert data['pair']['junction',12]['locks']==13

with (out/'summary.json').open('w') as f:
    print(json.dumps(summary,indent=2),file=f)
with (out/'by_seed.csv').open('w') as f:
    w = csv.writer(f,lineterminator='\n')
    w.writerow(('seed','supply','W1','free','terminal','area','reach','area-W1','flux_N','reach12','pair12'))
    for r in opus:
        i = r['seed']
        costs = [data[k][i,100]['locks'] for k in names[:-1]]
        w.writerow([i,r['LB0'],r['LB1'],*costs,costs[2]-int(r['LB1']),r['flux_N'],
                    data['reach'][i,12]['locks'],data['pair'][i,12]['locks']])
