"""Recheck every stored decision. Bootstrap whole sources, keeping all repeats together."""
from pathlib import Path
from collections import Counter
import csv,gzip,json,random,sys
assert __debug__
root=Path(__file__).resolve().parent/sys.argv[1]
jobs=list(map(json.loads,(root/'jobs.jsonl').read_text().splitlines()))
cost={(j['i'],j['arm'],j['k']):j['cpu'] for j in jobs if not j['status']}
def read(i,a,k=0):
    _,*rows,end=map(json.loads,gzip.open(root/f'{i}-{a}-{k}.gz'))
    return rows,end
def stable(t):
    copy={k:v for k,v in t.items() if k not in ('cpu_us','wall_us','geo')}
    copy['profile']=dict(t['profile'],stages=[[s,n,x] for s,_,n,x in t['profile']['stages']])
    return copy
data=[]
geo=Counter()
for i in range(4 if root.name=='dev' else 8):
    prefix,_=read(i,'roll')
    ref,_=read(i,'base')
    assert [(r['turn'],r['proposal'],r['nodes']) for r in ref]==[(r['turn'],r['path'],r['nodes']) for r in prefix if r['focus']]
    def check(a,k=0):
        ts,e=read(i,a,k)
        assert list(map(stable,ts))==list(map(stable,ref)),(i,a,k)
        return ts,e
    if root.name=='dev':check('profile')
    verify,_=check('cache_verify')
    for t in verify:
        g=t['geo']
        assert g['calls']==g['checked']
        geo.update(g)
    line=dict(i=i,turns='/'.join(str(t['turn']) for t in ref),nodes=sum(t['nodes'] for t in ref))
    for a in ('base','cache'):
        cpu=wall=proc=peak=0
        for k in range(1,4):
            ts,e=check(a,k)
            if a=='cache':
                for t,v in zip(ts,verify):
                    assert t['geo']==dict(v['geo'],checked=0)
            cpu+=sum(t['cpu_us'] for t in ts)
            wall+=sum(t['wall_us'] for t in ts)
            proc+=cost[i,a,k]
            peak=max(peak,e['image_peak_kib'])
        line.update({a+'_us':cpu,a+'_wall_us':wall,a+'_proc_s':round(proc,6),a+'_peak_kib':peak})
    data.append(line)
with (root/'pairs.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=data[0],lineterminator='\n')
    w.writeheader();w.writerows(data)
print(geo,'total job CPU',sum(j['cpu'] for j in jobs))
for suffix in ('_us','_wall_us','_proc_s','_peak_kib'):
    reduce=max if suffix=='_peak_kib' else sum
    b,c=(reduce(r[a+suffix] for r in data) for a in ('base','cache'))
    print(suffix,b,c,round(100*(1-c/b),3))
def savings(rows):
    return 100*(1-sum(r['cache_us'] for r in rows)/sum(r['base_us'] for r in rows))
rng=random.Random(6701)
boot=sorted(savings(rng.choices(data,k=len(data))) for _ in range(10000))
print('per source',[round(savings([r]),2) for r in data],'bootstrap',boot[250],boot[9749])
