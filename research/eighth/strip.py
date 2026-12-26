"""Necessary cost to expose a landing through deletion of original rows."""
from forms import forms
from functools import cache
LANDINGS=[set() for _ in range(10)]
for _,_,_,h,m in forms():
    if h<0:continue
    assert (m&1023)==1<<h
    a=m>>10
    LANDINGS[h].add(tuple((a>>j)&1023 for j in range(0,a.bit_length(),10)))

def runs(r):
    total=run=0
    for i in range(10):
        if (r>>i)&1:run=0
        else:
            total+=int(run%4==0)
            run+=1
    return total
SLICES=list(map(runs,range(1024)))

@cache
def floor_cost(rows,h):
    i=0;gaps=prereq=0
    while i<len(rows) and rows[i]>>h&1:
        gaps+=10-rows[i].bit_count()
        prereq=max(prereq,SLICES[rows[i]])
        i+=1
    return 1+max(prereq,(gaps+3)//4)

@cache
def shape_cost(rows,h):
    # 'gaps' and 'cuts' lower-bound the cells and locks used by prep.
    best=len(rows)*10+1
    def walk(i,target,gaps,cuts):
        nonlocal best
        cost=1+max(cuts,(gaps+3)//4)
        if cost>=best:return
        if i==len(rows) or not target:
            best=cost
            return
        r=rows[i]
        if not r&target[0]:
            walk(i+1,target[1:],gaps,cuts)
        walk(i+1,target,gaps+10-r.bit_count(),max(cuts,SLICES[r]))
    for landing in LANDINGS[h]:walk(0,landing,0,0)
    assert floor_cost(rows,h)<=best
    return best
