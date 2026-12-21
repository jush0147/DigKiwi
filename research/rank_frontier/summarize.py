"""Ex post only. Sums over aligned layers, not independent observations."""
import csv,lzma,sys,statistics,json
from collections import Counter
assert __debug__
def load(src):
    with lzma.open(src,'rt') as f:
        for r in csv.DictReader(f):
            assert None not in r and None not in r.values()
            yield {k:(v if k=='status' else int(v) if v else None) for k,v in r.items()}

rows=list(load(sys.argv[1]))
with open('../rolling_graph/prefix.csv') as f:
    prior=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
assert len(rows)==len(prior)*4==14948*4
for i,p in enumerate(prior):
    for j in range(4):
        r=rows[4*i+j]
        assert r['depth']==j+1 and all(r[k]==p[k] for k in ('game','lock','before'))
        if j==0:
            assert r['kept']==p['kept'] and r['global']==p['shared']
            assert r['lost']==p['shared']-p['from_first']
for j in range(1,5):
    a=[r for r in rows if r['depth']==j]
    print('depth',j,'eligibility',dict(Counter(r['status'] for r in a)))
    a=[r for r in a if r['status']=='ok']
    n=len(a)
    for k in ('oldparents newparents common kept oldstates edges head global full carried lost wrong '
              'b56 b112 b224 affected extra worst').split():
        v=[r[k] for r in a]
        print(k,'sum',sum(v),'avg',round(sum(v)/n,4),'positive',sum(x>0 for x in v),'max',max(v))
    print('global missing or wrong events',sum(r['lost']+r['wrong']>0 for r in a))
    for k in (0,1,2,4,8,16,32):
        totals=[sum(r[s+str(k)] for r in a) for s in ('safe','full','stored')]
        print('k',k,'safe/full/stored',*totals,'avg/%/avg',
              *[round(s/n*m,4) for s,m in zip(totals,(1,100,1))])
    print()
a=json.load(open('trial.json'))['arms']
for x in 'ABQSFZ':
    r=a[x]['totals']
    print(x,'vs A, savings % ns/ens/actual/e_actual',
          *(round(100*(1-r[k]/a['A']['totals'][k]),4) for k in ('ns','ens','actual','e_actual')))
