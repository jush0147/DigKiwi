"""Quantify over arbitrary families of optimal prefixes, including ties."""
from itertools import combinations
from roots_mid import read,dump
from game import Game,union
from width import representatives
from collections import Counter


def prove(g, atoms, p, level, upper, total, first=None):
    early=representatives(p,g.states,[level])
    free=representatives(p,g.states,range(level,g.g+1))

    def union_of_plans(mask):
        # Positive value is required at every retained son. Zero means impossible.
        f={a:1<<i if mask>>i&1 else 0 for i,a in enumerate(atoms)}
        for node,options in g.rule.items():
            f[node]=union(union(f[n] for n in branch)
                          for j,branch in options.items()
                          if (node[0]!=0 or first is None or g.kind(0,j)==first)
                          and all(f[n] for n in branch))
        return f[0,g.all]

    # A sufficient certificate at any budget.
    full=union_of_plans((1<<len(atoms))-1)
    assert full
    if all(any(p[j]&full&~p[e]==0 for e in early) for j in free):
        total['pointwise']+=1
        return None
    total['subset_tests']+=1
    # Any larger budget can use the all-prefix solution. All smaller menus
    # extend to exact size k, or have already been enumerated.
    for k in range(1,upper):
        past=[(union(p[e] for e in menu),menu) for menu in combinations(early,k)]
        for menu in combinations(free,k):
            m=union(p[j] for j in menu)
            if any(m&full&~b==0 for b,_ in past):
                total['direct']+=1
                continue
            need=union_of_plans(m)
            if not need:
                total['infeasible']+=1
            elif any(need&~b==0 for b,_ in past):
                total['joint']+=1
            else:
                total['exception']+=1
                return list(menu)
    return None


if __name__=='__main__':
    counts=Counter()
    local=Counter()
    cases=[]
    with open('target/families','w') as out:
        for i,(x,t,s) in enumerate(zip(read('input'),read('input.graph'),read('strong'),strict=True)):
            if not s:
                dump(out,None)
                continue
            g=Game(x,t)
            g.score()
            g.compile()
            a,p=g.pattern()
            line=[]
            for h in range(2):
                level=g.g-2+h
                k=len(s[0][h])
                bad=prove(g,a,p,level,k,counts)
                if bad:
                    cases.append((i,level,bad))
                    for first in sorted({g.kind(0,j) for j in g.opt[0,g.all]}):
                        assert prove(g,a,p,level,k,local,first) is None
                line.append(bad)
            dump(out,line)
    print('unrestricted',dict(counts))
    print('same first event in exceptions',dict(local))
    print('examples',cases)
