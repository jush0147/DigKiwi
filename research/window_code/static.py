"""All 512 binary functions of y up to interchanging the labels."""
from cover import *
from evaluate import weight
from math import lcm
from fractions import Fraction

rows=list(map(json.loads,open('target/rows')))
den=lambda r:r['n']*len(r['q'])*272*(18-weight(r['h']))
D=lcm(*map(den,rows))
by_x=[[0]*512 for i in range(10)] # y=9 always in the zero cell
target0=local=0
for a,ref in zip(rows,open('target/menus'),strict=True):
    ref=list(map(int,ref.split()))
    assert ref[2]==den(a)
    target0+=ref[3]*(D//den(a))
    local+=ref[4]*(D//den(a))
    for q,obj in a['data'].items():
        vals=table(obj)
        support=best_by_pair(vals)
        for x in {m//10 for m in support}:
            scale=D//den(a)*weight(x)*(272//(18-weight(x)))
            v={tuple(s.get(10*x+y,0)*weight(y) for y in range(10)) for s in vals.values()}
            best=max(map(sum,v))
            if best==sum(map(max,zip(*v))):
                continue
            left=[0]*512
            right=[0]*512
            for w in v:
                if not sum(w):continue
                acc=[0]
                for n in w[:9]:
                    acc += [a+n for a in acc]
                total=sum(w)
                for k,c in enumerate(acc):
                    left[k]=max(left[k],c)
                    right[k]=max(right[k],total-c)
            for k in range(512):
                by_x[x][k]+=scale*(left[k]+right[k]-best)
tot=list(map(sum,zip(*by_x)))
print('prior denominator',D,'roots',len(rows))
assert tot[0]==0 and max(tot)<=sum(map(max,by_x))<=local-target0
for i,v in enumerate(tot):
    if v==max(tot):print('best fixed set',i,[y for y in range(9) if i>>y&1])
for name,gain in [('none',0),('fixed',max(tot)),('known x',sum(map(max,by_x))),('local',local-target0)]:
    p=Fraction(target0+gain,D*len(rows))
    print(name,p,f'{float(p)*100:.8f}%')
with open('target/functions','w') as out:
    for i,v in enumerate(tot):print(i,v,*[s[i] for s in by_x],file=out)
