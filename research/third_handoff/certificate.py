"""R1740 width lower witnesses, directly scored in a separate scalar action tree."""
from game import *
from itertools import combinations
from functools import cache

def main():
    i,case,s,l,_,_=next(r for r in roots() if r[0]==1740)
    g=Game(case,s,l)
    print(i,case)
    assert g.words==draws('IOST',3)
    # Disclose the pair's identity immediately after the third lock.
    # At that time all future sources required here have been seen.
    tree={}
    for hist,raw in l:
        a,b,c=map(str,hist[:3])
        v=tree.setdefault(a,{}).setdefault(b,{}).setdefault(c,[0]*24)
        for w,t in enumerate(raw):v[w]|=int(t or '0',16)
    print('prefixes',len(tree),sum(map(len,tree.values())),
          sum(len(z) for v in tree.values() for z in v.values()))
    @cache
    def values(p):
        # Backward values after each prefix of length 1,2,3.
        ss={}
        for a,sub in tree.items():
            for b,choices in sub.items():
                for c,z in choices.items():
                    ss[a,b,c]=[sum((v>>p)&1 for v in z[w:w+2]) for w in range(0,24,2)]
                ss[a,b]=[sum(max(ss[a,b,c][k] for c in choices) for k in range(u,u+3))
                         for u in range(0,12,3)]
            ss[a]=sum(max(ss[a,b][u] for b in sub) for u in range(4))
        return ss
    def merged(p,q,d):
        # Use unit weights. Zero regret is equivalent for all positive weights.
        f=values(p)
        h=values(q)
        def second(a,b,u):
            if d==2:return f[a,b][u]+h[a,b][u]
            return sum(max(f[a,b,c][k]+h[a,b,c][k] for c in tree[a][b])
                       for k in range(3*u,3*u+3))
        return max(sum(max(second(a,b,u) for b in tree[a]) for u in range(4)) for a in tree)
    single={p:max(values(p)[a] for a in tree) for p in range(1000)}
    assert list(single.values())==g.stages(g.l)[0].tolist()
    common=[a for a in tree if all(values(p)[a]==v for p,v in single.items())]
    print('common across all triples',common)
    assert common==[str(['J',True,[799,1]])]
    with open('target/clashes','w') as out:
        for j in (1,2):
            for d in (2,3):
                n=0
                for a,b in combinations(range(10),2):
                    clashes=[]
                    for x in range(10):
                        for r in range(10):
                            p,q=[100*x+(10*t+r if j==1 else 10*r+t) for t in (a,b)]
                            if not single[p] or not single[q]:continue
                            z=merged(p,q,d)
                            if z<single[p]+single[q]:
                                clashes.append((single[p]+single[q]-z,p,q,single[p],single[q],z))
                    if clashes:
                        n+=1
                        print('xyz'[j],d,a,b,*max(clashes),file=out)
                    else:print('mergeable','xyz'[j],d,a,b)
                print('conflicts','xyz'[j],d,n)
                assert n==45 if d==3 else n==43

if __name__=='__main__':main()
