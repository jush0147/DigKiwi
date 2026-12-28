"""Command reconstruction for the witnesses, all with at least 17 rows left at the trigger."""
import sys
from functools import cache
sys.path.insert(0,'../multi_return')
sys.path.insert(0,'../contact_transfer')
from replay import prefix,run,event,games,pad
from native import invoke

@cache
def moves(b,g,p,x):
    raw=next(invoke('witness',[[b,g,p]],'witness',x))
    return {(d,tuple(v)):k for d,v,k,early in raw}

def next_g(g,d,b,v):
    return 9 if not d and sum(r.bit_count() for r in v)==4+sum(r.bit_count() for r in b) else max(3,g-int(d))

def advance(seq,state,p,d,v):
    h,g,b,t,holes=state
    c=seq[t]
    assert p in (h,c)
    keys=('H' if p!=c else '')+moves(b,g,p,holes[0])[d,v]
    return keys,(c if p!=c else h,next_g(g,d,b,v),v,t+1,holes[int(d):])

def follow(seq,state,pattern):
    h,g,b,t,holes=state
    if not pattern:
        assert not holes
        return []
    for p in sorted({h,seq[t]}):
        for d,v in moves(b,g,p,holes[0]):
            if d!=(pattern[0]=='D'):continue
            k,s=advance(seq,state,p,d,v)
            rest=follow(seq,s,pattern[1:])
            if rest is not None:return [k]+rest
