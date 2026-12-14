import csv,gzip,json,sys,hashlib
from pathlib import Path
from pilot import stable
assert __debug__
root=Path(__file__).resolve().parent
live='live' in sys.argv
arms=['base','cache']
if 'first' not in sys.argv:arms+=['repeat','template']
rows=[]
groups={}
for i in range(2):
    ref=None
    for arm in arms:
        p=root/f'{i}-{arm}'
        if live and p.with_suffix('.tmp').exists():
            raw=p.with_suffix('.tmp').read_bytes()
            ts=list(map(json.loads,raw.splitlines()[1:-1]))
        else:
            h,*ts,end=map(json.loads,gzip.open(p.with_suffix('.gz')))
            job=json.loads(p.with_suffix('.json').read_text())
            seed=str(int.from_bytes(hashlib.sha256(f'DigKiwi/A2/full/v1/{i}'.encode()).digest()[:8],'big'))
            assert job['seed']==seed==h['args'][0] and job['status']==0
            assert job['arm']==arm and job['i']==i
            assert end['pieces']==len(ts)
            result=(end['status'],end['pieces'],end['cleared'])
            if not live and ref is not None:assert outcome==result
            outcome=result
            def cpu(group):return sum(t['cpu_us'] for t in group)/1e6
            rows.append(dict(i=i,arm=arm,seed=seed,status=end['status'],pieces=len(ts),cleared=end['cleared'],
                nodes=sum(t['nodes'] for t in ts),cpu_s=round(job['cpu'],6),wall_s=round(job['wall'],6),peak_kib=end['image_peak_kib'],
                search_s=cpu(ts),continuing_s=cpu(t for t in ts if not t['terminal']),tail_s=cpu(t for t in ts if t['terminal']),
                tail_count=sum(t['terminal'] for t in ts),hits=sum(t.get('geo',{}).get('hits',0) for t in ts),
                probes=sum(t.get('geo',{}).get('probes',0) for t in ts)))
        groups[i,arm]=ts
        if ref is not None:
            for x,y in zip(ref,ts,strict=not live):
                assert stable(x)==stable(y),(i,x['turn'],[k for k,v in stable(x).items() if stable(y).get(k)!=v])
            print(i,arm,'equal turns',min(len(ref),len(ts)))
        if ref is None:ref=ts
if not live:
    with (root/'games.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)
    for a,b in zip(arms[::2],arms[1::2]):
        for field in ('cpu_s','wall_s','search_s','continuing_s','tail_s'):
            x,y=[sum(t[field] for t in rows if t['arm']==r) for r in (a,b)]
            print(a,b,field,x,y,round(100*(1-y/x),3))
        for i in range(2):
            x,y=[next(t['cpu_s'] for t in rows if t['arm']==r and t['i']==i) for r in (a,b)]
            print('source',i,round(100*(1-y/x),3))
        for start in (0,25,50,75):
            x,y=[sum(t['cpu_us'] for i in range(2) for t in groups[i,r] if start<=100-t['remaining']<start+25) for r in (a,b)]
            print('cleared',start,x,y,round(100*(1-y/x),3))
