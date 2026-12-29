"""Small-case check. Every lock, exact retained label, no dominance, no prepayment."""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import itertools,json,random,subprocess,sys
pieces='IOTSZJL'
slots={}
forms=defaultdict(set)
for p,m in json.loads((Path(__file__).resolve().parents[2]/'support/guideline.json').read_text())['minos'].items():
    a=m['coords']
    slots[p]=0
    for _ in range(4):
        a=[(x,-y)for y,x in a]
        widths=Counter(y for y,_ in a)
        slots[p]=max(slots[p],sum(n%2 for n in widths.values()))
        for y in widths:
            xs=[x for v,x in a if v==y]
            assert max(xs)-min(xs)+1==len(xs)
        floor=min(widths)
        if widths[floor]!=1:continue
        foot=next(x for y,x in a if y==floor)
        for h in range(10):
            b=[0]*3
            for y,x in a:
                if not 0<=h+x-foot<10:break
                if y>floor:b[y-floor-1]|=1<<(h+x-foot)
            else:forms[p,h].add(tuple(b))
assert [slots[p] for p in pieces]==[4,0,2,2,2,2,2]

def odd(u):
    return sum(len(x)%2 for x in f'{u:010b}'.split('1'))
@lru_cache(None)
def erase(rows):
    out=[]
    for flag in itertools.product([0,1],repeat=len(rows)):
        keep=tuple(u for u,x in zip(rows,flag)if not x)
        gone=[u for u,x in zip(rows,flag)if x]
        out.append((sum(10-u.bit_count()for u in gone),sum(map(odd,gone)),keep+(0,)*(3-len(keep))))
    return out

def brute(h,q,mode):
    best=[255]*len(h)
    current={(0,q[0],(),0,0)}
    for t,c in enumerate(q[1:],1):
        nxt=set()
        for d,r,rows,bank,points in current:
            for p,m in {(r,c),(c,r)}:
                nxt.add((d,m,rows,bank+4,points+slots[p]*mode))
                for cost,need,b in erase(rows):
                    if cost>bank or mode*need>points:continue
                    for f in forms[p,int(h[d])]:
                        if any(x&y for x,y in zip(b,f)):continue
                        best[d]=min(best[d],t)
                        if d+1<len(h):
                            z=tuple(x|y for x,y in zip(b,f)if x|y)
                            nxt.add((d+1,m,z,bank-cost,points-mode*need))
        current=nxt
        if best[-1]<255:break
    return best

def check(exe):
    rng=random.Random(336)
    tests=[]
    for h in range(10):
        for p in pieces:
            for q in pieces:tests.append((str(h),p+q))
    for j in range(800):
        n=1+j%5
        h=str(rng.randrange(10))
        for _ in range(n-1):h+=rng.choice('0123456789'.replace(h[-1],''))
        q=''.join(rng.choices(pieces,k=rng.randint(2,8)))
        tests.append((h,q))
    for j in range(60):
        tests.append((['1010101','4545454','9898989'][j%3],''.join(rng.choices(pieces,k=10))))
    counts=[]
    for mode in [0,1]:
        raw=subprocess.check_output([exe,str(mode)],text=True,input=''.join(f'{h} {q}\n'for h,q in tests))
        n=0
        for (h,q),line in zip(tests,raw.splitlines(),strict=True):
            a=list(map(int,line.split()))
            b=brute(h,q,mode)
            assert a==b,(h,q,mode,a,b)
            n+=len(a)
        counts.append(n)
    print(json.dumps(dict(cases=len(tests),prefixes=counts,slots=slots)))
if __name__=='__main__':check(sys.argv[1])
