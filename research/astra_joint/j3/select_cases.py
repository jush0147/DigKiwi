"""Reconstruct all screening denominators from archived U16 panels."""
import csv,gzip,json
from run import here,sources
with (here/'screen.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('source turn dug pace_lag_x100 gap strict_wins eligible'.split())
    for i,p in enumerate(sources[:3]):
        candidates=[]
        for line in gzip.open(p):
            t=json.loads(line)
            n=t.get('turn',-1)
            if not 40<=n<=99:continue
            d=100-t['remaining']
            rows=sorted(t['panel'][0],key=lambda r:(r['ranking'],r['root']))
            lag=100*n-161*d
            gap=wins=None
            if len(rows)>=2:
                gap=rows[1]['ranking']-rows[0]['ranking']
                wins=sum(x<y for x,y in zip(rows[0]['scores'],rows[1]['scores'],strict=True))
            valid=gap is not None and gap<=20 and 5<=wins<=11
            w.writerow([i,n,d,lag,gap,wins,int(valid)])
            if valid:candidates.append((lag,n))
        print(i,len(candidates),min(candidates))
        assert min(candidates)[1]==[53,40,52][i]
