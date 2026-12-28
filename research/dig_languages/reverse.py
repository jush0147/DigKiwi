"""Second calculation. Merge equal frontiers, expand each board's residual
language independently, then use a bit per candidate subfamily."""
from collections import defaultdict,Counter
from functools import cache
from audit import stream,P
import sys


@cache
def bits(d):
    # All 2**d subsets in increasing order of cardinality.
    sub = sorted(range(1<<d),key=int.bit_count)
    select = [sum(1<<i for i,m in enumerate(sub) if m>>j&1) for j in range(d)]
    return select, [m.bit_count() for m in sub]


def check(mode):
    transitions = defaultdict(list)
    for u,b,j,edges in stream():
        for x,v,g in edges:
            if g>=mode:
                transitions[u,b].append((j,x,v))

    @cache
    def lang(u,b,h):
        out = set()
        for j,x,v in transitions[u,b]:
            if x == h:
                continue
            p = P[j]
            out.add((p,x))
            if u.bit_count()<5:
                for w,z in lang(u|1<<j,v,x):
                    out.add((p+w,z*10+x))
        return out

    hist = defaultdict(Counter)
    depths = []
    front = {(0,-1,(0,)):1}
    for r in range(7):
        depths.append([sum(front.values()),sum(n*len(k[2]) for k,n in front.items()),
                       max(len(k[2]) for k in front)])
        print(r,len(front),depths[-1],flush=True)
        nxt = Counter()
        for (u,h,boards),mult in front.items():
            if 0<r<6:
                # For every suffix, union all subset bits that include a
                # usable board. Intersect these unions over demanded suffixes.
                select,weights = bits(len(boards))
                masks = defaultdict(int)
                for b,m in zip(boards,select):
                    for atom in lang(u,b,h):
                        masks[atom] |= m
                valid = defaultdict(lambda:-1)
                for (w,z),m in masks.items():
                    valid[w] &= m
                def cost(m):
                    return weights[(m&-m).bit_length()-1]
                common = -1
                for w,m in valid.items():
                    k = str(r)+str(r+len(w))
                    hist['F'+k][cost(m)] += mult
                    common &= m
                    if len(w)>1:
                        for i in range(1,len(w)):
                            m &= valid[w[:i]]
                        hist['J'+k][cost(m)] += mult
                if valid:
                    hist['U'+str(r)*2][cost(common)] += mult
            if r<6:
                child = defaultdict(set)
                for b in boards:
                    for j,x,v in transitions[u,b]:
                        if x!=h:
                            child[j,x].add(v)
                for (j,x),s in child.items():
                    nxt[u|1<<j,x,tuple(sorted(s))]+=mult
        front = nxt
    for line in open('target/res'+str(mode)):
        code,*fields = line.split()
        if code=='depth':
            assert depths[int(fields[0])] == list(map(int,fields[1:]))
        if code[0] in 'FJU':
            total,_,_,peak = map(int,fields[:4])
            cnt = hist.pop(code)
            assert sum(cnt.values())==total and max(cnt)==peak
            assert [cnt[i] for i in range(1,peak+1)] == list(map(int,fields[7:])),(code,cnt)
    assert not hist
    print('All frontier counts and all F, J, U cover histograms match.')
    if mode!=1:
        return

    # Walk each solution word. At a cut, recompute the remaining legal
    # columns and use a membership test in independently expanded languages.
    @cache
    def select(u,h,boards,p):
        if len(boards)<2:
            return boards
        cols=[{x for j,x,v in transitions[u,b] if x!=h and P[j]==p} for b in boards]
        return tuple(b for b,m in zip(boards,cols) if not any(m<other for other in cols))

    @cache
    def advance(u,h,boards,p):
        tab=defaultdict(set)
        for b in boards:
            for j,x,v in transitions[u,b]:
                if x!=h and P[j]==p:
                    tab[x].add(v)
        return {x:tuple(sorted(v)) for x,v in tab.items()}

    total=0
    last=''
    for line in open('target/solutions1'):
        w,holes,c=line.split()
        key=''.join(a+b for a,b in zip(w,holes,strict=True))
        assert key>last and ''.join(sorted(w))==P
        last=key
        u,h,boards=0,-1,(0,)
        passes=0
        for i,p in enumerate(w):
            x=int(holes[i])
            if i:
                atom=w[i:],int(holes[i:][::-1])
                if any(atom in lang(u,b,h) for b in select(u,h,boards,p)):
                    passes|=1<<(i-1)
            boards=advance(u,h,boards,p)[x]
            u |= 1<<P.index(p)
            h=x
        assert boards and passes==int(c)
        total+=1
    assert total==depths[-1][0]
    print('Six-dig membership and five pruning decisions match for',total,'positive words.')


if __name__=='__main__':
    check(int(sys.argv[1]))
