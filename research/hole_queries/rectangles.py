"""Cross-check the threshold experiment by routing literal lists of points.
No bitwise support recurrence or precomputed threshold tables are used here.
"""
from collections import defaultdict
from functools import cache
import json
from views import groups,bits

def checks(d,expected):
    # Every induced box is represented by the tuple of surviving points.
    old=list(d)
    supports=[set(divmod(w,10) for w in bits(d[p])) for p in old]
    allrows=tuple(range(len(old)))
    points=tuple(sorted(set.union(*supports)))
    @cache
    def cuts(box):
        sides=[]
        for q in [0,1]:
            order=sorted(box,key=lambda b:b[q])
            for i in range(1,len(order)):
                if order[i-1][q]!=order[i][q]:
                    sides.append((tuple(sorted(order[:i])),tuple(sorted(order[i:]))))
        return sides

    @cache
    def children(rows,t):
        groups=defaultdict(list)
        for i in rows:
            groups[old[i][t]].append(i)
        return tuple(tuple(x) for x in groups.values())

    @cache
    def together(rows):
        return set.union(*(supports[i] for i in rows))

    @cache
    def depth(box,first):
        labels=children(allrows,0) if first else ((i,) for i in allrows)
        if any(together(group).issuperset(box) for group in labels):
            return 0
        return 1+min(max(depth(a,first),depth(b,first)) for a,b in cuts(box))

    @cache
    def adaptive(rows,t,box,left,rate):
        if not box:
            return 0
        if t==len(old[rows[0]]) or any(supports[i].issuperset(box) for i in rows):
            return len(box)
        # Play immediately, possibly abandoning points with no winning suffix.
        opt=0
        for group in children(rows,t):
            matched=tuple(w for w in box if w in together(group))
            if len(matched)>opt:
                opt=max(opt,adaptive(group,t+1,matched,rate,rate))
        if left:
            for x,y in cuts(box):
                if opt==len(box):
                    break
                opt=max(opt,adaptive(rows,t,x,left-1,rate)+adaptive(rows,t,y,left-1,rate))
        return opt

    a,b,c,one=expected
    assert depth(points,True)==a and depth(points,False)==b
    assert adaptive(allrows,0,points,1,1)==one
    assert adaptive(allrows,0,points,c,c)==len(points)
    if c:
        assert adaptive(allrows,0,points,c-1,c-1)<len(points)
    for obj in (adaptive,depth,cuts,children,together):
        obj.cache_clear()

if __name__=='__main__':
    n=0
    with open('target/routes') as f:
        for (key,g,d),row in zip(groups(),map(json.loads,f),strict=True):
            assert list(key)==row[:4]
            checks(d,row[-1])
            n+=1
    assert n==1440
    print('OK rectangles',n)
