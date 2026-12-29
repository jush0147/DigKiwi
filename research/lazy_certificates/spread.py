"""The two panels have different status. Never pool their rates."""
import json,sys,csv,gzip
from fractions import Fraction
from pathlib import Path

d=Path(sys.argv[1])
def rho(pair):
    n,b=pair
    return Fraction(n,b) if b else float('inf')
def panel(folder):
    source=list(map(json.loads,gzip.open(folder/'values.gz')))
    multi=[r for r in source if 'test'in r]
    values=json.loads((folder/'radii.json').read_bytes())
    assert len(multi)==len(values)
    curve=[]
    for z,r in zip(multi,values,strict=True):
        assert (z['i'],z['t'])==(r['i'],r['t'])
        a,b=rho(r['radius']),rho(r['adaptive']['flex'])
        assert a<=b
        curve.append((z['i'],z['t'],a,b))
    better=[(i,t,str(a),str(b))for i,t,a,b in curve if b>a]
    def count(f):
        hits=[z for z in multi if f(z['test'])]
        return [len(hits),len(set(z['i']for z in hits))]
    return dict(queries=len(source),multi=len(multi),pair=count(lambda s:s['pair']),
                nominalFails=count(lambda s:s['fixed']>0),adaptiveFails=count(lambda s:s['flex']>0),
                improved=better,improved_starts=len({r[0]for r in better}),
                first_pass_budget=[[v['i'],v['t']]for v in values if 'initial' in v],
                thresholds=[dict(K=str(k),fixed=sum(a>=k for i,t,a,b in curve),
                                 adaptive=sum(b>=k for i,t,a,b in curve))
                            for k in [1,Fraction(6,5),Fraction(3,2),2,3,4,8,16,32,64,float('inf')]])
both={k:panel(d/k)for k in ['blind','dev']}
(d/'spread.json').write_text(json.dumps(both,indent=1)+'\n')
for k,v in both.items():
    print(k,v['multi'],len(v['improved']),v['improved_starts'],v['first_pass_budget'])
    print(v['thresholds'])
