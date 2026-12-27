"""Scalar success counts batched over candidate codes. No tied-action filtering."""
from itertools import combinations
from functools import lru_cache
from collections import Counter
import numpy as np
from game import Game,bits
from roots_mid import read,dump


def numeric(g,codes):
    # In one state, maximize separately within each publicly known word prefix
    # and (before Z) choice of code, or (after Z) observed cell of x.
    cells=sorted({v for code in codes for v in code})
    expand=np.array([[int(v in code) for code in codes] for v in cells],dtype=np.int32)
    member=np.array([[v>>h&1 for v in cells] for h in g.valid],dtype=np.int32)
    def early(i):
        _,d,_,_,G=g.states[i]
        return d+G>g.g
    @lru_cache(None)
    def solve(i):
        n,d,_,_,_=g.states[i]
        if d>=g.g-2:
            return np.array([[g.U[i]>>(h*g.n+j)&1 for h in g.valid]
                             for j in range(g.n)],dtype=np.int32) @ member
        value=None
        for j,m,_ in g.edges[i]:
            assert m==g.all
            a=solve(j)
            if not early(i) and early(j):a=a@expand
            if n<g.g-3:
                # Rows of a are indexed by the next (possibly partial) prefix.
                A=sorted({w[:n+1] for w in g.x['words']})
                B=sorted({w[:n] for w in g.x['words']})
                a=np.array([[int(w.startswith(u))for w in A]for u in B],dtype=np.int32)@a
            value=a if value is None else np.maximum(value,a)
        return value
    values=solve(0)
    solve.cache_clear()
    assert values.shape==(1,len(codes))
    return values[0].tolist()


def clique(V,edges):
    return next(t for k in reversed(range(1,len(V)+1)) for t in combinations(V,k)
                if all(p in edges for p in combinations(t,2)))


def check(g,a,r):
    V=g.valid
    all_x=sum(1<<h for h in V)
    pairs=list(combinations(V,2))
    codes=[list(bits(all_x)),[all_x]]
    for h,v in pairs:
        m=(1<<h)|(1<<v)
        codes.append([m,*bits(all_x-m)])
    codes.extend(a[1])
    counts=numeric(g,codes)
    best,delayed=counts[:2]
    assert (best,delayed)==(r[0][0],r[0][1][1])
    assert all(v==best for v in counts[38:])
    result={(h,v):best-u for (h,v),u in zip(pairs,counts[2:38],strict=True)}
    assert min(result.values())>=0
    w=clique(V,{p for p in pairs if result[p]})
    assert len(w)<=len(a[0])
    return result,w


if __name__=='__main__':
    D=[{},{}]
    C=Counter()
    verified=0
    with open('target/pairs','w') as out:
        for i,(x,t,r,a) in enumerate(zip(read('input'),read('input.graph'),read('analysis'),
                                         read('signals'),strict=True)):
            if not a or len(a[0])==1:
                dump(out,None)
                continue
            result,w=check(Game(x,t),a,r)
            verified+=38+len(a[1])
            C[len(a[0]),len(w)]+=1
            dump(out,[w,[[h,v,u] for (h,v),u in result.items()]])
            for (h,v),loss in result.items():
                if not loss:continue
                for kind in (0,1):
                    base=kind*int(x['holes'][-1])
                    pair=tuple(sorted(((h-base)%10,(v-base)%10)))
                    D[kind].setdefault(i,set()).add(pair)
            print(i,'alphabet',len(a[0]),'clique',w,'edges',sum(u>0 for u in result.values()))
    print('clique bounds',sorted(C.items()),'numeric checks',verified)
    for kind,mapping in enumerate(D):
        allpairs=set(combinations(range(kind,10),2))
        assert set.union(*mapping.values())==allpairs
        mask={i:sum(1<<j for j,e in enumerate(sorted(allpairs)) if e in E)
              for i,E in mapping.items()}
        # A small set of witnesses, one per unordered pair.
        def choose(todo):
            if not todo:return []
            bit=todo&-todo
            return min(([i]+choose(todo&~v) for i,v in mask.items() if v&bit),key=len)
        choose=lru_cache(None)(choose)
        roots=choose((1<<len(allpairs))-1)
        print(('absolute','relative')[kind],len(allpairs),'pairs',roots)
        for i in roots:
            print(i,' '.join(f'{h}{v}'for h,v in sorted(mapping[i]&allpairs)))
            allpairs-=mapping[i]
        assert not allpairs
