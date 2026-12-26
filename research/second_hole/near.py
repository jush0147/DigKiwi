"""Post-hoc radius-one and radius-two stress test. Only modify old holes after the top one."""
from score import readlines,solve
from frontier import pareto
import sys,json
from fractions import Fraction
from itertools import zip_longest
if sys.argv[1]=='generate':
    a=list(readlines('roots'))[1536]
    h=a['holes']
    for i in range(1,5):
        for x in '0123456789':
            if x in h[i-1:i+2]:continue
            new=h[:i]+x+h[i+1:]
            print(json.dumps(dict(a,holes=new,id=new)))
elif sys.argv[1]=='two':
    from itertools import product
    a=list(readlines('roots'))[1536]
    h=a['holes']
    for tail in product('0123456789',repeat=4):
        new=h[0]+''.join(tail)
        if any(b==c for b,c in zip(new,new[1:])):continue
        if sum(b!=c for b,c in zip(h,new))!=2:continue
        print(json.dumps(dict(a,holes=new,id=new)))
else:
    inputs=sys.argv[2:] or ['near','nres']
    for a,z in zip_longest(*map(readlines,inputs)):
        cells=solve(a,z,True)
        bad={v[:3] for v in cells if v[4]!=v[5]}
        results=[]
        for key,front in pareto(a,z,bad):
            for x,y in front[1:]:
                gap=Fraction(y-front[0][1],front[0][0]-x)
                results.append((gap,key,front))
        print(a['holes'],len(bad),max(results,default=None))
