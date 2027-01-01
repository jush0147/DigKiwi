"""Minimax depth and optimal coverage when a question compares one column."""
from functools import cache
from views import bits, maximal, union, trie

# For g=4 the first coordinate is the constant fourth old column.
TESTS = tuple((axis, c, sum(1<<xy for xy in range(100) if divmod(xy,10)[axis]<=c))
              for axis in range(2) for c in range(9))

def splits(m):
    # Discard tests inducing the same partition on m.
    seen=set()
    for axis,c,test in TESTS:
        x=m & test
        if x and x!=m and x not in seen:
            seen.update((x,m^x))
            yield (axis,c),x,m^x

def depth(masks):
    masks=maximal(masks)
    @cache
    def dp(m):
        if any(m & x == m for x in masks):
            return 0
        best=9
        for _,a,b in splits(m):
            if best==1:
                break
            x=dp(a)
            if x+1<best:
                best=min(best,1+max(x,dp(b)))
        assert best<=8
        return best
    return dp(union(masks))

class Axis:
    """A budget is restored after every lock. Keep prior answers."""
    def __init__(self, paths):
        self.next={}
        self.active={}
        self.easy={}
        def insert(t,p):
            if isinstance(t,int):
                self.active[p]=t
                self.easy[p]=(t,)
                return
            self.next[p]=tuple(p+(x,) for x in t)
            for x,u in t.items():
                insert(u,p+(x,))
            self.easy[p]=maximal(v for sub in self.next[p] for v in self.easy[sub])
            self.active[p]=union(self.easy[p])
        insert(trie(paths),())

    def solve(self,limit):
        @cache
        def score(p,m,b):
            if not m:
                return 0
            limit_here=m.bit_count()
            if any(m & x == m for x in self.easy[p]):
                return limit_here
            if b:
                opt=0
                for _,a,c in splits(m):
                    opt=max(opt,score(p,a,b-1)+score(p,c,b-1))
                    if opt==limit_here:
                        break
                # A nontrivial test always exists for two distinct points.
                # Its outcomes may both ignore the answer and play identically.
                return opt
            opt=0
            for q in self.next[p]:
                match=m & self.active[q]
                if match.bit_count()>opt:
                    opt=max(opt,score(q,match,limit))
                    if opt==limit_here:
                        break
            return opt
        best=score((),self.active[()],limit)
        score.cache_clear()
        return best

def stats(paths,levels):
    a=Axis(paths)
    total=a.active[()].bit_count()
    first=depth(levels[0].values())
    last=depth(paths.values())
    if not last:
        return [0,0,0,total]
    one=a.solve(1)
    size=1
    if one<total:
        size=max(first,2)
        while size<last and a.solve(size)<total:
            size+=1
    assert first<=size<=last
    return [first,last,size,one]
