"""Alternative lower proof for q=8, bypassing partitions(), ysets(), dominance and search()."""
from itertools import combinations
from model import *

def catalogue8():
    # Two disjoint pairs, or a single triple. Singletons are always feasible.
    valid={}
    for n in (2,3):
        for group in combinations(range(10),n):
            mask=sum(1<<k for k in group)
            valid[group]=sum(1<<j for j,f in enumerate(F.values()) if
                all(good(f,(mask<<(10*x))&ALL) for x in range(10)))
    for group,m in valid.items():
        if len(group)==3:yield m
    for a,b in combinations(combinations(range(10),2),2):
        if not set(a)&set(b):yield valid[a]&valid[b]

def verify(catalog,name,get,goal):
    ids=defaultdict(int)
    for j,i in enumerate(F):
        ids[get(cases[i][1],i)]|=1<<j
    opts=sorted([sum(1<<j for j,m in enumerate(catalog) if m&g==g)
                 for g in ids.values()],key=int.bit_count)
    if goal is None:
        assert not opts[0]
        print(name,'empty intersection')
        return
    calls=0
    def exists(rows,t):
        nonlocal calls
        calls+=1
        if not rows:return True
        if t==1:
            both=rows[0]
            for x in rows[1:]:
                both&=x
                if not both:return False
            return True
        # No dominance or memoization. Try every table accepted by the first group.
        for b in bits(rows[0]):
            if exists([x for x in rows[1:] if not (x>>b)&1],t-1):return True
        return False
    assert not exists(opts,goal-1)
    print(name,'ruled out',goal-1,'nodes',calls)

if __name__=='__main__':
    cat=list(catalogue8())
    assert len(cat)==750
    verify(cat,'free',lambda h,i:i,4)
    verify(cat,'tail1',lambda h,i:h[-1],None)
    verify(cat,'tail2',lambda h,i:h[-2:],8)
    verify(cat,'tail3',lambda h,i:h[-3:],4)
    verify(cat,'head2',lambda h,i:h[:2],None)
    verify(cat,'ends',lambda h,i:h[0]+h[-1],7)
    verify(cat,'count_tail',lambda h,i:(len(h),h[-2:]),6)
    verify(cat,'count_head',lambda h,i:(len(h),h[:2]),5)
