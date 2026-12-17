"""Descriptive drill-down only. Recompute selection from roll, count work once per turn."""
from pathlib import Path
import json,gzip,csv
here=Path(__file__).resolve().parent
def turns(root,i,arm,k=0):
    _,*ts,end=map(json.loads,gzip.open(root/f'{i}-{arm}-{k}.gz'))
    return ts
for split,n in [('dev',4),('test',8)]:
    root=here/split
    rows=[]
    for i in range(n):
        roll=turns(root,i,'roll')
        expected=[]
        for j,t in enumerate(roll):
            if t['hold'] is None or t['terminal'] or t['turn']+t['remaining']>161:
                continue
            if not expected or (j and t['spawned']>roll[j-1]['spawned']):
                expected.append(j)
            if len(expected)==2:
                break
        ref=turns(root,i,'cache_verify')
        assert [t['turn'] for t in ref]==expected
        for j,t in enumerate(ref):
            assert (t['world_count'],t['world_width'],t['target'],t['plan'])==(16,36,6,32)
            row=dict(source=i,turn=t['turn'],after=int(j>0),g=t['g'],remaining=t['remaining'],
                     nodes=t['nodes'],**t['geo'])
            for a in ('base','cache'):
                for k in (1,2,3):
                    row[f'{a}{k}']=turns(root,i,a,k)[j]['cpu_us']
            rows.append(row)
    with (root/'entries.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print(split,len(rows),sum(r['nodes'] for r in rows))
    for after in (0,1):
        subset=[r for r in rows if r['after']==after]
        b,c=(sum(r[a+str(k)] for r in subset for k in (1,2,3)) for a in ('base','cache'))
        print('after',after,'us',b,c,'saving %',round(100*(1-c/b),2))
    for k in (1,2,3):
        b,c=(sum(r[a+str(k)] for r in rows) for a in ('base','cache'))
        print('round',k,'saving %',round(100*(1-c/b),2))
    # Post-hoc sensitivity to system noise. Preserve all data in the primary estimate.
    from statistics import median
    totals=[([sum(r[a+str(k)] for r in rows if r['source']==i) for k in (1,2,3)])
             for a in ('base','cache') for i in range(n)]
    b,c=totals[:n],totals[n:]
    print('median of three per source %',100*(1-sum(map(median,c))/sum(map(median,b))))
    print('leave one source out %',[round(100*(1-(sum(map(sum,c))-sum(y))/(sum(map(sum,b))-sum(x))),2) for x,y in zip(b,c)])
