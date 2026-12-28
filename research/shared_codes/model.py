"""Input family and bitset identities. Bit index 10*x+y denotes an absolute hole pair."""
from collections import Counter,defaultdict
from functools import cache
import lzma,json

def read(name):
    with lzma.open('../one_spare/evidence/'+name+'.xz','rt') as f:
        yield from map(json.loads,f)

def bits(n):
    while n:
        a=n&-n
        yield a.bit_length()-1
        n-=a

def union(it):
    r=0
    for v in it:r|=v
    return r

ALL=sum(1<<k for k in range(100) if k%11)
cases=list(read('input'))
original={i:([int(x,16) for x in ff],len(t),len(l)) for i,ff,t,k,l in read('menus')}
def allowed(i):
    c=int(cases[i][1][-1])
    return ALL&~(1023<<(10*c))
F={i:tuple(z|(ALL^allowed(i)) for z in ff) for i,(ff,k,l) in original.items() if k>1}
assert len(F)==234 and all(union(f)==ALL for f in F.values())
def good(f,m):return any(m&v==m for v in f)
def accepts(f,table):return all(good(f,m) for m in table)
def maximal(s):
    res=[]
    for a in sorted(set(s),key=lambda x:(-x.bit_count(),x)):
        if a and all(a&v!=a for v in res):res.append(a)
    return tuple(res)

def ysets(f):
    # Knowing x, a class of y must be feasible on every row, separately.
    r=(1023,)
    for x in range(10):
        sets=maximal(((v>>(10*x))&1023)|(1<<x) for v in f)
        r=maximal(a&b for a in r for b in sets)
    return r

Y={i:ysets(f) for i,f in F.items() if original[i][2]>1}
assert len(Y)==205
def adj(f,m=ALL):
    # Edge means the pair cannot share a class.
    return {k:m^union(v for v in f if v>>k&1) for k in bits(m)}
A={i:adj(f) for i,f in F.items()}
