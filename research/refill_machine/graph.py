"""Frozen successful old prefixes and projections of their visible states."""
from collections import defaultdict
from itertools import permutations
import json
import lzma
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'hole_queries'))
from views import bits, union, maximal, source

def archived(name):
    with lzma.open(Path('..')/name, 'rt') as rows:
        yield from map(json.loads,rows)

def inputs(table):
    old={(a,k):(left,w,h) for a,k,left,(b,w,h),_ in archived('one_pause/evidence/states.xz') if w[0]!='-' and len(h)<=4}
    assert len(old)==282
    if table=='routes':
        return old
    assert table=='cases'
    left,w,h=old[3,43]
    return {(3,i):(left,'O'+''.join(word),h) for i,word in enumerate(permutations(w[1:]))}

def read(table='routes'):
    prior=iter(archived('hole_queries/evidence/'+table+'.xz'))
    states=inputs(table)
    for a,k,us,roots,cost in source(table):
        left,w,h=states[a,k]
        g=len(h)
        assert cost['upper']==0
        for z,(placed,saved,b,rows) in enumerate(roots):
            assert (placed,saved) in (tuple(w[:2]),tuple(w[:2][::-1]))
            if not rows: continue
            supports=[defaultdict(int) for _ in us]
            for route,at,worlds in rows:
                path=tuple((p,*v) for p,v in route[:g+int(at<g)])
                for xy,mask in worlds:
                    for j in bits(mask):
                        supports[j][path]|=1<<xy
            for u,d in zip(us,supports):
                if d:
                    prev=next(prior)
                    assert prev[:5]==[a,k,z,u,g]
                    assert prev[5]==union(d.values()).bit_count()
                    yield prev,dict(d),(b,saved,w[2:],left)
    assert next(prior,None) is None

def mass(b):
    return sum(x.bit_count() for x in b)

def physical(d,start,g):
    board,held,queue,left=start
    state={(): (0,0,9,held,tuple(board))}
    for path in d:
        for j,a in enumerate(path):
            p=path[:j+1]
            if p in state: continue
            t,dug,height,saved,b=state[p[:-1]]
            assert t==j and dug<g and a[0] in (saved,queue[j])
            new_hold=queue[j] if a[0]==saved else saved
            diff=mass(a[1:])-mass(b)
            assert diff%10 in (3,4)
            if diff%10==3:
                dug+=1
                height-=1
            elif diff==4:
                height=min(9,left-dug)
            state[p]=(t+1,dug,height,new_hold,a[1:])
        assert state[path][1]==g
    return state

def index(d,start,g):
    ids=physical(d,start,g)
    nxt=defaultdict(dict)
    support=defaultdict(int)
    for p,s in ids.items():
        if p:
            nxt[p[:-1]][p[-1]]=p
    sem={}
    for p in sorted(ids,key=len,reverse=True):
        if p in d:
            sem[p]=('end',d[p])
            support[p]=d[p]
        else:
            sem[p]=tuple(sorted((a,sem[q]) for a,q in nxt[p].items()))
            support[p]=union(support[q] for q in nxt[p].values())
    known={}
    for p,s in ids.items():
        assert known.setdefault(s,sem[p])==sem[p]
    return ids,nxt,sem,dict(support)
