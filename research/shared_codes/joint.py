from model import *
U=tuple(bits(ALL))

def greedy(roots):
    # For every existing colour, keep all single points that may be added.
    groups=[]
    accepts_next=[]
    remaining=ALL
    deg={k:union(A[i][k] for i in roots).bit_count() for k in U}
    while remaining:
        k=max(bits(remaining),key=lambda j:(-sum(a>>j&1 for a in accepts_next),deg[j]))
        b=1<<k
        possible=[i for i,z in enumerate(accepts_next) if z&b]
        if not possible:
            possible=[len(groups)]
            groups.append(0)
            accepts_next.append(ALL)
        def update(j):
            g=groups[j]|b
            cap=accepts_next[j]
            for i in roots:
                ext=union(v for v in F[i] if g&v==g)
                cap&=ext
            return cap
        # Place in the tightest colour.
        choice=min(possible,key=lambda j:accepts_next[j].bit_count())
        accepts_next[choice]=update(choice)
        groups[choice]|=b
        remaining^=b
    return groups

def clique(roots):
    links={k:union(A[i][k] for i in roots) for k in U}
    ans=[]
    left=ALL
    while left:
        k=max(bits(left),key=lambda j:(links[j]&left).bit_count())
        ans.append(k)
        left&=links[k]
    return ans

def graph_color(i):
    groups=[]
    bans=[]
    remaining=ALL
    while remaining:
        k=max(bits(remaining),key=lambda j:(sum(a>>j&1 for a in bans),A[i][j].bit_count()))
        b=1<<k
        possible=[j for j,z in enumerate(bans) if not z&b]
        if not possible:
            possible=[len(groups)]
            groups.append(0);bans.append(0)
        j=max(possible,key=lambda j:bans[j].bit_count())
        groups[j]|=b
        bans[j]|=A[i][k]
        remaining^=b
    return groups

if __name__=='__main__':
    c=Counter()
    with open('target/faces','w') as out:
        for i in F:
            print(i,*(f'{v:x}' for v in F[i]),file=out)
            k=original[i][1]
            g=greedy([i])
            assert len(g)==k and accepts(F[i],g)
            ct=graph_color(i)
            l=len(clique([i]))
            ok=accepts(F[i],ct)
            c[l-k,len(ct)-k,ok]+=1
            if not ok or l!=k:print('R',i,'greedy clique',l,'opt',k,'graph',len(ct),'valid',ok)
    print('clique gap, graph gap, valid',sorted(c.items()))
    print('full constraints',len(F),'greedy matched all known optima')
