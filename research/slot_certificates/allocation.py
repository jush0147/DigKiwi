"""Audit modular supporting functions on all positive roots; no simulated policy."""
from value import *
from fractions import Fraction as F
def allocate(a,z):
    n=len(a['holes'])+1
    allslots=(1<<n)-1
    d,p,by=pay(a,z,range(1<<n))
    best=p[-1]
    assert best>0
    # Lexicographic tie breaks on representatives/signatures. One optimal a and
    # a single optimal b per (x,q) before r. Only thereafter choose a witness j.
    trig=min(k for k,t in by.items() if t[-1]==best)
    qs=a['q'] if n>=5 else '-'
    rs={q:'-' if n<6 else ('IJLOSTZ' if len(qs)==1 else qs.replace(q,'')) for q in qs}
    cells=defaultdict(list)
    for row in z['table'][trig]:
        out=defaultdict(dict)
        for j,x,q,r in sorted(row):
            for k in (qs if q=='-' else q):
                for t in (rs[k] if r=='-' else r):out[x,k].setdefault(t,j)
        for key,menu in out.items():cells[key].append(menu)
    weights=[0]*(n+1)
    for (x,k),opts in cells.items():
        for j in max(opts,key=len).values():weights[j+1]+=1 if x in (0,9) else 2
    assert sum(weights)==best
    for mask,v in enumerate(p):
        assert weights[0]+sum(w for i,w in enumerate(weights[1:]) if (mask>>i)&1)<=v
    losses=[best-p[allslots^(1<<j)] for j in range(n)]
    assert sum(losses)<=best-weights[0]
    necessary=sum(w>0 for w in losses)
    optimum=min(mask.bit_count() for mask,v in enumerate(p) if v==best)
    upper=sum(w>0 for w in weights[1:])
    assert necessary<=optimum<=upper
    return trig,d,weights,losses,necessary,optimum,upper

def main():
    for path,sol in [('target/both','target/lazy'),('target/roots3','target/new3')]:
        stat=Counter()
        for a,z in looper(path,sol):
            if not z['table']:continue
            result=allocate(a,z)
            low,k,high=result[-3:]
            stat.update(dict(positive=1,low_tight=low==k,high_tight=high==k,certified=low==high))
            if path.endswith('3'):print(a['id'],result)
        print(path,dict(stat))
if __name__=='__main__':main()
