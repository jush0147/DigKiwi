"""One public menu. The fitting rule never sees the realized continuation."""
from collections import defaultdict
from itertools import combinations,permutations
from panel import packet,eligible


def choose(o,raw):
    if not raw or any(lo!=hi for lo,hi in raw.values()):
        return
    by_pair=defaultdict(list)
    for (a,b,c),(lo,hi) in raw.items():
        by_pair[a,b].append((c,lo))
    bag=packet(o)[2]
    histories=[''.join(p) for p in permutations(bag,2)]
    best=None
    menu=None
    for prefix,group in sorted(by_pair.items()):
        for (a,x),(b,y) in combinations(sorted(group),2):
            ax=[(x>>(2*j)&3).bit_count() for j in range(12)]
            by=[(y>>(2*j)&3).bit_count() for j in range(12)]
            delta=[v-u for v,u in zip(ax,by)]
            pos=sum(d>0 for d in delta)
            neg=sum(d<0 for d in delta)
            if not (0<pos<=6 and 0<neg<=6):
                continue
            # The two moves are each assigned exactly six histories.
            # Only ties can be used to fill empty slots.
            selected=sorted(range(12),key=lambda j:-delta[j])[:6]
            choices=[int(j not in selected) for j in range(12)]
            matched=sum((ax,by)[i][j] for j,i in enumerate(choices))
            reverse=sum((ax,by)[1-i][j] for j,i in enumerate(choices))
            assert matched==sum(map(max,ax,by))
            assert matched+reverse==sum(ax)+sum(by)
            gain=matched-max(sum(ax),sum(by))
            rank=(gain,matched,pos+neg)
            if best is None or rank>best:
                best=rank
                menu=dict(prefix=prefix,options=(a,b),bag=bag,counts=(ax,by),
                          match=dict(zip(histories,choices)),masks=[x,y],
                          matched=matched,reverse=reverse,gain=gain,
                          global_fixed=max(x.bit_count() for x,y in raw.values()))
    return menu


def select(tape,maps):
    for o in tape:
        if eligible(o):
            m=choose(o,maps.get(o['locked'],{}))
            if m:
                return o['locked'],m
    return None,None
