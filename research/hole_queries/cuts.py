"""Exact arbitrary predicates, prefix counts and a controller with no saved answers."""
from collections import defaultdict
from functools import cache
from itertools import combinations_with_replacement
from views import bits, union, maximal, trie

def cover(masks):
    """Return one smallest collection covering the union, using a rare pivot."""
    masks=maximal(masks)
    target=union(masks)
    order=[(tuple(m for m in masks if m>>i & 1),i) for i in bits(target)]
    order.sort(key=lambda x:len(x[0]))
    @cache
    def solve(left):
        if not left:
            return ()
        choices=next(block for block,i in order if left>>i & 1)
        for x in choices:
            if x & left == left:
                return (x,)
        return min(((m,)+solve(left & ~m) for m in choices),key=len)
    result=solve(target)
    solve.cache_clear()
    return result

def levels(d,g):
    bins=[defaultdict(int) for _ in range(g+1)]
    for path,v in d.items():
        for j,row in enumerate(bins,1):
            row[path[:j]]|=v
    return bins

def double(opts,forget):
    if forget:
        # At most two distinct actions, at most one policy per action.
        return maximal(x|y for i,xs in enumerate(opts) for ys in opts[i+1:]+[(0,)]
                       for x in xs for y in ys)
    flat=maximal(v for group in opts for v in group)
    return maximal(x|y for x,y in combinations_with_replacement(flat,2))

def menus(node,forget=False):
    # For each action: supports from choosing that action immediately, followed
    # by one arbitrary binary question per remaining lock until the seam.
    return [(v,) if isinstance(v,int) else double(menus(v,forget),forget)
            for v in node.values()]

def lower(k):
    return max((v+(1<<j)-1)>>j for j,v in enumerate(k))

def analyze(paths,g):
    lv=levels(paths,g)
    k=[len(cover(s.values())) for s in lv]
    t=trie(paths)
    opts=menus(t)
    f=maximal(x for xs in opts for x in xs)
    r=len(cover(f))
    v=union(paths.values()).bit_count()
    any1=max(m.bit_count() for m in double(opts,False))
    forget=max(m.bit_count() for m in double(menus(t,True),True))
    upfront=max((a|b).bit_count() for a,b in combinations_with_replacement(maximal(paths.values()),2))
    assert (r<=2)==(any1==v)
    assert (k[-1]<=2)==(upfront==v)
    assert lower(k)<=r<=k[-1] and max(upfront,forget)<=any1<=v
    return lv,[v,k,r,any1,forget,upfront,[hex(x) for x in f]]
