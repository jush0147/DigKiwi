"""Second implementation using the guideline file, board closures and direct orders."""
from collections import defaultdict,Counter
from itertools import permutations
from functools import lru_cache,cache
from audit import P,pack,static,rows
from analyze import moves

# Build ordinary masks from rotations in the project. The anchor x is the hole.
forms=[(pack(v),str(x),p) for x in range(10) for p in P for v in static([],x,p)]
assert len(forms)==88
def reduce_rows(u):
    if u<1023:return u
    a=u%1024
    return reduce_rows(u>>10)*(1 if a==1023 else 1024)+(0 if a==1023 else a)

@lru_cache(maxsize=120000)
def drop(b):
    return [(reduce_rows(b|m),x,p) for m,x,p in forms if not m&b]

@cache
def optimistic(v,rem):
    return {x+y for b,x,p in drop(v) if p in rem
            for _,y,q in drop(b) if q in rem and p!=q and x!=y}

def screen():
    found=0
    hist=Counter()
    origins=defaultdict(set)
    for l in open('target/places'):
        v,m,b=map(int,l.split())
        origins[b].update(str(x) for x in range(10) if m>>x&1)
    for b in sorted(origins):
        ends=defaultdict(set)
        for r,a,p in drop(b):
            if origins[b]=={a}:continue
            for s,c,q in drop(r):
                if a==c or p==q:continue
                rem=P.replace(p,'').replace(q,'')
                for t,d,z in drop(s):
                    if z in rem and c!=d:
                        ends[a+c+d].add((t,rem.replace(z,'')))
        found+=len(ends)
        for h,items in sorted(ends.items()):
            # Intersect blocked columns before computing the full set.
            blocked=1023^(1<<int(h[-1]))
            for v,_ in items:blocked&=v
            if blocked:continue
            allowed=set().union(*(optimistic(v,r) for v,r in items))
            n=sum(w[0]!=h[-1] for w in allowed)
            hist[n]+=1
            if n>=73:yield b,h,n
    print('independent relaxed check',len(origins),found,sum(hist.values()),sorted(hist.items()))

def verify_graph(b,h):
    # A missing query must never be mistaken for unreachability.
    stack={(b,P)}
    for i in range(5):
        nxt=set()
        for v,r in stack:
            for p in r:
                for x in ([int(h[i])] if i<3 else range(10)):
                    if static(rows(v),x,p):
                        assert (v,p,9-i) in groups
                    if i<4:
                        nxt.update((u,r.replace(p,'')) for u in moves[v,p,9-i,x])
        stack=nxt

@cache
def orders(w):
    # Deadline description, no carry simulation.
    return tuple(''.join(seq) for seq in permutations(P,5)
                 if all(w.index(p)<=i+1 for i,p in enumerate(seq)))
@cache
def tail(v,p,q):
    return sum(1<<(10*x+y) for x in range(10) for y in range(10)
               if x!=y and any(moves[t,q,5,y] for t in moves[v,p,6,x]))
def matrix(b,h):
    a,d,e=map(int,h)
    out={}
    for p in P:
        for u in moves[b,p,9,a]:
            for q in P.replace(p,''):
                for v in moves[u,q,8,d]:
                    for r in P.replace(p,'').replace(q,''):
                        for z in moves[v,r,7,e]:
                            for s,t in permutations(P.replace(p,'').replace(q,'').replace(r,''),2):
                                k=p+q+r+s+t
                                out[k]=out.get(k,0)|tail(z,s,t)
    return out

if __name__=='__main__':
    groups={(int(v),P[int(p)],int(g)) for v,p,g in map(str.split,open('target/query'))}
    want=[(int(v),h.zfill(3),int(m)) for v,h,m in map(str.split,open('target/candidates'))]
    assert list(screen())==sorted(want)
    words=[''.join(w) for w in permutations('IJLOSTZ') if w[0]<w[1]]
    actual=[]
    for b,h,m in want:
        if m!=81:continue
        verify_graph(b,h)
        table=matrix(b,h)
        for w in words:
            cover=0
            for seq in orders(w):cover|=table.get(seq,0)
            if (cover&~(1023<<(10*int(h[-1])))).bit_count()==81:actual.append((b,h,w))
    expect=[(int(v),h,w) for v,h,w,*_ in map(str.split,open('target/stats'))]
    assert actual==expect
    print('universal by deadline inequalities',len(actual))
