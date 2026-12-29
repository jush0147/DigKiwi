"""Join the independent forward trace checks to the frozen rows."""
import json,gzip,sys
from pathlib import Path
src,work=map(Path,sys.argv[1:])
count={}
n=len(json.loads((src/'draw.json').read_bytes())['seeds'])
v=list(map(json.loads,gzip.open(src/'values.gz')))
out=[]
for i in range(n):
    data=list(map(json.loads,gzip.open(work/f'{i}.gz')))
    for z in data:
        r=v[len(out)]
        for k in ('i','t','arms','scores'):
            assert r[k]==z[k],(i,z['t'],k)
        for k,val in z['stats'].items():count[k]=count.get(k,0)+val
        out.append([i,z['t'],z['stats']])
assert len(out)==len(v)
assert count['paths']==sum(z['stats'].get('visits',0)for z in v)
assert count['cells']>=9*sum(z['stats']['rows']for z in v)
if (src/'covers.json').exists():
    a=json.loads((src/'covers.json').read_bytes())['sum']
    for k in ('groups','paths','distinct'):assert a[k]==count[k]
print(count)
(src/'checked.json').write_text(json.dumps({'summary':count,'data':out})+'\n')
