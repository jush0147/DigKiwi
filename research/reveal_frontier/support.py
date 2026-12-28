"""Post hoc diagnostics of deterministic Pareto points and packed timings."""
from fractions import Fraction
from pathlib import Path
import sys,json
s,d=map(Path,sys.argv[1:])
data=json.loads((s/'trade.json').read_bytes())
missing=[]
for v in data['curves']:
    f=v['f']
    for r,b in f[1:-1]:
        lo=max(Fraction(y-b,r-x) for x,y in f if x<r)
        hi=min(Fraction(b-y,x-r) for x,y in f if x>r)
        if lo>hi:
            missing.append([v['i'],v['t'],r,b,str(lo),str(hi)])
changed=[[z['i'],z['t']] for z in data['curves'] if z['switchRequired']]
a,l,p=json.loads((s/'paired.json').read_bytes())['totals']
z=dict(unsupported=missing,positions=len(set(tuple(x[:2])for x in missing)),
       starts=len(set(x[0]for x in missing)),changed=changed,
       mandatory_starts=len(set(x[0]for x in changed)),packed_over_loss=p/l,
       combined=(p+a)/(l+a))
(d/'support.json').write_text(json.dumps(z,indent=1)+'\n')
print('unsupported',len(missing),z['positions'],z['starts'],'change',len(changed),z['mandatory_starts'],z['combined'])
