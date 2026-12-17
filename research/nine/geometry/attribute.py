"""Compute pooled fractions from measured repeat costs and separate plain runs."""
import json,gzip,csv
from pathlib import Path
here=Path(__file__).resolve().parent
def read(i,arm):
    h,*ts,e=map(json.loads,gzip.open(here/f'dev/{i}-{arm}-0.gz'))
    return ts
rows=[]
for i in range(4):
    for j,(b,t) in enumerate(zip(read(i,'base'),read(i,'profile'),strict=True)):
        assert b['turn']==t['turn'] and b['draw']==t['draw'] and b['proposal']==t['proposal']
        g=t['geo']
        row=dict(i=i,turn=t['turn'],after=int(j>0),cpu_ns=b['cpu_us']*1000,calls=g['calls'],single=g['single'],
                 changed=g['reducible_calls'],pairs=g['pairs'],timer=g['timer_ns'],raw=g['raw_ns'],
                 heights=g['generation_ns'][0],push=g['generation_ns'][1],optimistic=g['optimistic_ns'])
        for z,key in enumerate(('pair','piece','surface')):
            row[key+'_hits']=g['hits'][z]
            row[key+'_ns']=g['saved_ns'][z]
        rows.append(row)
with (here/'costs.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
    w.writeheader();w.writerows(rows)
for sample in (rows,rows[::2],rows[1::2]):
    a={k:sum(x[k] for x in sample) for k in rows[0]}
    print(a)
    for k in ['heights','push','pair_ns','piece_ns','surface_ns','optimistic']:
        print(k,round(100*a[k]/a['cpu_ns'],4))
