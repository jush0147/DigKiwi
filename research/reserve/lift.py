"""Necessary conditions from immutable ordinary row identities. No simulation."""
from functools import lru_cache

ROW=1023


def anchors(cap,holes):
    """Greedy least sequence of feasible anchor heights in the relaxed problem."""
    last=[-1]*10
    floor=0
    out=[]
    for x in holes:
        floor=max(floor,last[x]+1)
        while floor<len(cap) and cap[floor]&(1<<x):
            floor+=1
        out.append(floor)
        last[x]=floor
    return tuple(out)


@lru_cache(maxsize=1024)
def gaps(missing):
    # Minimum numbers of arbitrary and non-O horizontal slices to fill
    # disjoint missing runs. For the latter, free dominoes cost nothing.
    pieces=non_o=0
    for run in format(missing,'010b').split('0'):
        pieces+=(len(run)+3)//4
        non_o+=len(run)%2
    return pieces,non_o


@lru_cache(maxsize=20)
def slices(x,upper):
    # Any connected footprint of length <=3 containing x. The only
    # detached upper singleton is at x-1 or x+1. Empty is always allowed.
    out=set()
    for n in (1,2,3):
        for a in range(max(0,x-n+1),min(x,10-n)+1):
            out.add(((1<<n)-1)<<a)
    if upper:
        out.update(1<<z for z in (x-1,x+1) if 0<=z<10)
    return tuple(sorted(out))


@lru_cache(maxsize=32768)
def row_cost(missing,options):
    states={missing}
    for x,upper in options:
        available=slices(x,upper)
        states.update([m^s for m in states for s in available if m&s==s])
        if 0 in states:
            return 0,0
    return tuple(map(min,zip(*(gaps(m) for m in states))))


def costs(cap,holes):
    """Return cumulative certificates before every dig, ignoring hidden rows."""
    z=anchors(cap,holes)
    total=charge=area=0
    out=[]
    prev=0
    missing=0
    for j,floor in enumerate(z):
        # Any row below this anchor is gone BEFORE this dig. Also no
        # later dig can supply cells to that row. Count all such deadlines.
        for y in range(prev,min(floor,len(cap))):
            m=ROW^cap[y]
            missing+=m.bit_count()
            opts=tuple((holes[i],z[i]<y) for i in range(j) if z[i]<=y)
            a,b=row_cost(m,opts)
            area=max(area,(missing-3*j+3)//4)
            total=max(total,a,area)
            charge=max(charge,b)
        prev=floor
        out.append((floor,area,total,charge))
    return out


def visible(rows,garbage_rows):
    """Only the exposed board enters the certificate. Domain is valid 100L."""
    assert 1<=garbage_rows<=9 and len(rows)==20
    cap=rows[garbage_rows:]
    assert all(0<=r<ROW for r in cap)
    masks=[ROW^r for r in reversed(rows[:garbage_rows])]
    assert all(m.bit_count()==1 for m in masks)
    holes=[m.bit_length()-1 for m in masks]
    assert all(x!=y for x,y in zip(holes,holes[1:]))
    return costs(cap,holes)


def excludes(cost,locks,remaining,non_o):
    _,_,prep,charged=cost
    return remaining+prep>locks or remaining+charged>non_o
