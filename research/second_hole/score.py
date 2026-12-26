"""Two compatible depths, same policy. 10 columns of y per objective, no floating point."""
import csv, json, sys
from collections import defaultdict,Counter
from fractions import Fraction
from functools import lru_cache
from itertools import zip_longest

P='IJLOSTZ'
X=1<<20
L=1024
WIDTH=21
UNIT=sum(1<<(WIDTH*i) for i in range(10))
SPAN=WIDTH*10
HI=sum(1<<(WIDTH*i+WIDTH-1) for i in range(40))
weight=lambda x:1 if x in (0,9) else 2
def vmax(a,b):
    # sentinel in each lane protects all other lanes against borrowing.
    choose=(((a|HI)-b)&HI)>>(WIDTH-1)
    return b^((a^b)&(choose*((1<<WIDTH)-1)))

def read(v,y):
    return tuple((v>>(WIDTH*y+SPAN*j))&((1<<WIDTH)-1) for j in range(4))

@lru_cache(None)
def domain(qs,m):
    # pre = first m newly revealed pieces, final = next draw, never a decision input before lock m
    last={}
    def rec(t,s):
        s=s or tuple(range(7))
        if len(t)==m:
            last[t]=s
        else:
            for k in s:rec(t+(k,),tuple(i for i in s if i!=k))
    rec((),tuple(P.index(c) for c in qs))
    sizes=set(map(len,last.values()))
    assert len(sizes)==1
    n=sizes.pop()
    expand=defaultdict(list)
    for t,allowed in last.items():
        for j in range(m+1):
            expand[t[:j]+(7,)*(4-j)].append((t,tuple(range(n))))
        for j,v in enumerate(allowed):
            expand[t+(v,)+(7,)*(3-m)].append((t,(j,)))
    return last,dict(expand),n

@lru_cache(None)
def wide(mask):
    return sum(1<<(i*WIDTH) for i in range(10) if mask>>i&1)

def matrices(a,z):
    m=len(a['holes'])-2
    last,expand,n=domain(a['q'],m)
    for heads,rows in z['table']:
        assert len(heads)==m
        support={}
        for tag,mask in rows:
            x=tag[0]
            assert x!=int(a['holes'][-1])
            assert not mask&(1<<x)
            for pre,slots in expand[tuple(tag[1:])]:
                key=x,pre
                if key not in support:support[key]=[0]*n
                v=support[key]
                for j in slots:v[j]|=mask
        for (x,pre),v in support.items():
            assert all(k&X for k in v)
            y=sum(wide(k&1023) for k in v)
            direct=sum(wide((k>>10)&1023) for k in v)
            b=UNIT*n
            # X then Y, Y then X, X+Y, Y requiring an immediate dig after X
            packed=(b*L+y) | ((y*L+b)<<SPAN) | ((b+y)<<(2*SPAN)) | (direct<<(3*SPAN))
            yield tuple(heads),x,pre,packed

def solve(a,z,trace=False):
    assert a['id']==z['id']
    m=len(a['holes'])-2
    last,_,n=domain(a['q'],m)
    M=len(last)*n
    den=(18-weight(int(a['holes'][-1])))*272*M
    best={}
    for heads,x,pre,val in matrices(a,z):
        key=heads[:-1],x,pre
        best[key]=vmax(val,best.get(key,0))
    # A single decision remains. At m=1 use matrices again for the blind-b score.
    for j in range(m-1,0,-1):
        levels=defaultdict(int)
        for (h,x,t),v in best.items():levels[h,x,t[:-1]]+=v
        best={}
        for (h,x,t),v in levels.items():
            key=h[:-1],x,t
            best[key]=vmax(v,best.get(key,0))
    if m==1:
        levels={(h,x,t):v for h,x,t,v in matrices(a,z)}
    def w(x,y):return weight(x)*weight(y)*(272//(18-weight(x)))
    totals=[0]*5
    blind=defaultdict(int)
    largest=0
    for (h,x,t),v in levels.items():
        score=sum(w(x,y)*(read(v,y)[1]//L) for y in range(10) if y!=x)
        blind[x,t]=max(blind[x,t],score)
    cells=[]
    for (h,x,t),v in best.items():
        assert len(h)==0 and len(t)==1
        for y in range(10):
            if x==y:continue
            first,second,both,imm=read(v,y)
            Xval,YgivenX=divmod(first,L)
            Yval,XgivenY=divmod(second,L)
            assert YgivenX<=Yval<=XgivenY<=Xval<=M
            assert imm<=Yval and max(Xval+YgivenX,Yval+XgivenY)<=both<=Xval+Yval
            gap=Xval+Yval-both
            assert bool(gap)==(Xval>XgivenY)==(Yval>YgivenX)
            largest=max(largest,gap)
            if m==1:assert not gap
            totals=[u+w(x,y)*v for u,v in zip(totals,[Xval,Yval,YgivenX,XgivenY,imm])]
            if trace:cells.append((x,y,P[t[0]],Xval,Yval,YgivenX,XgivenY,imm,both))
    if trace:return cells
    sx,sy,yx,xy,now=totals
    assert 0<=sum(blind.values())<=sy<=sx<=den
    return dict(id=a['id'],g=m+2,den=den,X=sx,Y=sy,YatX=yx,XatY=xy,now=now,blind=sum(blind.values()),gap=largest)

def readlines(path):
    with open('target/'+path) as f:yield from map(json.loads,f)

def run(src,tbl,out):
    ref=list(csv.DictReader(open('../double_return/points.csv')))
    stats=Counter()
    with open(out,'w') as f:
        for i,(a,z) in enumerate(zip_longest(readlines(src),readlines(tbl))):
            r=solve(a,z)
            idx=a.get('idx',i)
            if not 'idx' in a or a['observed']:
                orig=ref[idx]
                assert orig['id']==r['id'] and Fraction(r['X'],r['den'])==Fraction(int(orig['all']),int(orig['den'])),(i,r,orig)
            row=dict(idx=idx,source='dev' if idx<1058 else 'trial',act=a.get('act',''),**r)
            if not i:
                w=csv.DictWriter(f,fieldnames=row.keys(),lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            stats.update(z['stats'])
    print(i+1,dict(sorted(stats.items())))
if __name__=='__main__':run(*sys.argv[1:])
