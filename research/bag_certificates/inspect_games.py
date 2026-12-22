"""Check refill boundaries from ordinary-cell conservation and summarize the sample."""
from collections import Counter
from statistics import mean
from math import ceil
import csv
import json
import lzma

assert __debug__
samples = open('seeds.txt').read().splitlines()
games = {}
returns = Counter()
with lzma.open('trial.xz','rt') as fp:
    for seed in samples:
        rows = []
        for line in fp:
            x = json.loads(line)
            if 'status' in x:
                assert x['seed']==seed and x['status']=='finish' and x['pieces']==len(rows)
                break
            o = x['observation']
            assert o['locked']==len(rows) and len(o['next'])==5
            assert all(ch==' ' for ch in x['deadline'])
            g = o['garbage_rows']
            d = 100-o['remaining']
            assert x['spawned']==d+g
            holes = [1023 ^ mask for mask in reversed(o['rows'][:g])]
            assert all(h.bit_count()==1 for h in holes)
            cells = sum(mask.bit_count() for mask in o['rows'][g:])
            if rows:
                delta = d-prev_d
                lost = prev_cells+4-delta-cells
                assert delta in (0,1) and lost%10==0 and 0<=lost<=40
                after = 9 if not (lost or delta) else max(3,prev_g-delta)
                assert g==min(after,100-d)
                assert prev_holes[delta:]==holes[:prev_g-delta]
                if prev_g<9==g:
                    assert delta==lost==0
                    returns[prev_g]+=1
            prev_g,prev_d,prev_cells,prev_holes = g,d,cells,holes
            rows.append((g,d,[h.bit_length()-1 for h in holes],x['decision']))
        games[seed] = rows
    assert not fp.read()
totals = list(map(len,games.values()))
print('N,locks,mean,min,max',len(totals),sum(totals),mean(totals),min(totals),max(totals))
print('p_upper at zero hits',1-0.05**(1/len(games)))
print('returns',sum(returns.values()),dict(sorted(returns.items())))
for seed,stop in [('16462594726098985187',130),('7822461489662632519',109)]:
    for i in range(stop-3,stop+1):
        print(seed,i,*games[seed][i])
rows = list(csv.DictReader(open('calls.csv')))
for target in ['159','161']:
    for mode in ['Stock','Aligned','Direct','Both']:
        sel = [r for r in rows if r['target']==target and r['mode']==mode]
        v = sorted(int(r['cpu_ns'])/1e6 for r in sel)
        print(target,mode,'calls',len(sel),'nodes',sum(int(r['nodes']) for r in sel),
              'p50,p95,p99,max',*[v[ceil(q*len(v))-1] for q in (.5,.95,.99,1)])
