"""Exact sensitivity of the loose envelope to bounded nonnegative reweighting."""
import sys,json,csv,ast
from fractions import Fraction
from functools import reduce
from reprice import memo
import family
family.cache=memo
from compile_tree import build,FULL
from records import emit

def missing(f,a,b):
    # Maximal sets in A outside B. Family 0 is empty, 1 is {empty}.
    # A maximal set omitting the first variable cannot be extendible by adding it.
    @memo
    def steps(a,b):
        if a==b:return ()
        if a==1:return ((0,0,0),) if not b else ()
        i,l,h=f.nodes[a]
        while b and f.nodes[b][0]<i:b=f.nodes[b][1]
        if a==b:return ()
        if b and f.nodes[b][0]==i:_,x,y=f.nodes[b]
        else:x,y=b,0
        return ((0,l,f.either(h,x)if x else h),(1<<i,h,y))
    @memo
    def count(a,b):
        return sum(count(c,d)if c else 1 for _,c,d in steps(a,b))
    def walk(a,b,x=0):
        for bit,c,d in steps(a,b):
            if not c:yield x
            elif count(c,d):yield from walk(c,d,x|bit)
    return count(a,b),walk(a,b)

def jobs(stream,table):
    wanted={(int(r['i']),int(r['t'])):r for r in table if r['sweepLoss']=='1'}
    for z in map(json.loads,stream):
        k=(z['i'],z['t'])
        if k not in wanted:continue
        row=wanted.pop(k)
        g=3+len(z['items'][0]['w'])
        f,keys,s=build(g,z['items'],1500000)
        v=s(FULL)
        A=reduce(f.either,v,1)
        B=reduce(f.either,(x for m,x in zip(keys,v)if m in ast.literal_eval(row['anyBonus'])),1)
        yield k,f,A,B,keys,v
        f.free()
    assert not wanted

def closure(f,xs):
    # Reconstruct the downward closure independently by splitting masks.
    if not xs:return 0
    used=reduce(int.__or__,xs)
    if not used:return 1
    bit=used&-used
    hi=closure(f,[x^bit for x in xs if x&bit])
    lo=closure(f,[x for x in xs if not x&bit])
    any_bit=f.product(f.power(bit),hi)
    return f.either(any_bit,lo) if lo else any_bit

def solve(k,f,A,B,keys,v):
    n,xs=missing(f,A,B)
    m,ys=missing(f,B,0)
    xs,ys=list(xs),list(ys)
    assert (n,m)==(len(xs),len(ys))and m>0
    assert B==closure(f,ys)
    assert A==closure(f,xs+ys)
    weight=lambda x:1 if x in(0,9)else 2
    base=[272*weight(r)*weight(s)//(18-weight(r))for _,r,s,e in f.worlds]
    def mass(x):
        val=0
        while x:
            val+=base[(x&-x).bit_length()-1]
            x&=x-1
        return val
    best=None
    for x in xs:
        ratio,y=max((Fraction(mass(y&~x),mass(x&~y)),y)for y in ys)
        if best is None or ratio<best[0]:best=(ratio,x,y)
    assert best is not None
    ratio,x,y=best
    assert ratio>=1
    # Check the exact transition via fresh integer revaluation of the original DAGs.
    for num in [ratio.numerator,ratio.numerator+1]:
        w=[c*(num if x>>j&1 else ratio.denominator)for j,c in enumerate(base)]
        assert (f.score(A,w)==f.score(B,w))==(num==ratio.numerator)
    return dict(i=k[0],t=k[1],additional=n,retained=m,bound=str(ratio),
                extra=mass(x&~y),lost=mass(y&~x),total=mass(x),
                moves=[m for m,a in zip(keys,v)if f.win(a,x)],witness=f.pieces(x))

if __name__=='__main__':
    rows=[solve(*z)for z in jobs(sys.stdin,csv.DictReader(open(sys.argv[1])))]
    rows.sort(key=lambda x:Fraction(x['bound']))
    print(json.dumps(dict(count=len(rows),additional=sum(r['additional']for r in rows),
          comparisons=sum(r['additional']*r['retained']for r in rows),
          strict={t:sum(Fraction(r['bound'])<t for r in rows)for t in (2,3,5,10,20)},rows=rows),
          separators=(',',':')))
