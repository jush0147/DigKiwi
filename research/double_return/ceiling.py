"""A second negative certificate. No kicks, cap limit, relative closure or blocker pruning.
Enumerate even unreachable grounded triggers. Fix the entire suffix before choosing a.
"""
from functools import lru_cache
from collections import Counter
import json
M=1023
pieces='IJLOSTZ'
shape=json.load(open('../../support/guideline.json'))['minos']
def row_slices(p):
    cells=shape[p]['coords']
    out=set()
    for _ in range(4):
        bottom=min(y for y,x in cells)
        left=min(x for y,x in cells)
        for dx in range(-left,10-max(x for y,x in cells)):
            out.add(tuple(sum(1<<(x+dx) for y,x in cells if y==i)
                        for i in range(bottom,max(y for y,x in cells)+1)))
        cells=[(x,-y) for y,x in cells]
    return sorted(out)
shapes={p:row_slices(p) for p in pieces}
for p in pieces:
    for t in shapes[p]:
        for m in t:
            z=m//(m&-m)
            assert z&(z+1)==0
def trim(b):
    while b and not b[-1]:b=b[:-1]
    return tuple(b)
@lru_cache(150000)
def move(b,h,p,dig):
    # row 0 is the top garbage. Translate shape up from row 0 or row 1.
    B=(M^(1<<h),)+b+(0,)*4
    out=set()
    for t in shapes[p]:
        if dig and t[0]!=1<<h:continue
        for y in ([0] if dig else range(1,len(b)+2)):
            if any(B[y+i]&v for i,v in enumerate(t)):continue
            if y and not any(B[y+i-1]&v for i,v in enumerate(t)):continue
            rows=list(B)
            for i,v in enumerate(t):rows[y+i]|=v
            out.add(trim([v for v in rows[1:] if v!=M]))
    return tuple(out)
def count(b):
    return sum(x.bit_count() for x in b)
def choose(c,H):
    yield c,H
    if c!=H:yield H,c

def profile(a,x,tail):
    g=len(a['holes'])
    holes=tuple(map(int,a['holes']))+(x,)
    assert holes[-2]!=x and len(tail)==g-2
    bag=set(a['q'])
    for p in tail:
        bag.remove(p)
        if not bag:bag=set(pieces)
    tape=a['tape']+tail
    pile=trim(a['pile'])
    critical=set()
    @lru_cache(None)
    def suffix(b,H,d,n):
        if d==g+1:return {''}
        h=holes[d]
        out=set()
        for p,u in choose(tape[2+d+n],H):
            for z in move(b,h,p,True):
                out.update(suffix(z,u,d+1,n))
            if n==2:continue
            for z in move(b,h,p,False):
                for rest in suffix(z,u,d,n+1):
                    if (x,tail) in [(2,'TZJ'),(0,'LIJ'),(1,'LIS')]:
                        critical.add((d,n,b,H,tape[2+d+n],p))
                    typ='Z' if count(z)>count(b) else 'C'
                    code=str(d)+typ+str(int(bool(b and b[0]>>h&1)))+str(int(bool(z and z[0]>>h&1)))
                    out.add(code+' '+rest)
        return frozenset(out)
    roots={(z,u) for p,u in choose(tape[1],tape[0]) for z in move(pile,holes[0],p,False)
            if count(z)==count(pile)+4}
    seen=(trim(a['actual']),a['carry'])
    assert seen in roots
    ok=Counter()
    for z,u in sorted(roots):ok.update(suffix(z,u,0,0))
    res=sorted(suffix(*seen,0,0))
    size=suffix.cache_info().currsize
    suffix.cache_clear()
    if critical:print('all successful P states',sorted(critical))
    return len(roots),size,res,dict(sorted(ok.items()))

def exchange(a):
    h=int(a['holes'][0])
    b=trim(a['actual'])
    assert h==1 and a['carry']=='O' and a['tape'][2:4]=='JT'
    c=(991,905,512,512,512)
    e=(1016,1016,512,512,512)
    f=(1017,512,512,512)
    assert c in move(b,h,'J',False) and f in move(c,h,'T',False)
    assert e in move(b,h,'T',False) and f in move(e,h,'J',False)
    print('688 geometric exchange',b,c,e,f)
if __name__=='__main__':
    a=list(map(json.loads,open('target/roots')))
    print('bottom widths',[(p,sorted(set(v[0].bit_count() for v in shapes[p]))) for p in pieces])
    exchange(a[688])
    for i,x,t in [(76,2,'TZJ'),(688,0,'LIJ'),(688,1,'LIS'),(688,1,'LIJ'),(236,0,'I'),(418,0,'J'),
                  (76,2,'TJZ'),(76,3,'TJZ'),(76,3,'TZJ')]:
        print(i,x,t,*profile(a[i],x,t),flush=True)
