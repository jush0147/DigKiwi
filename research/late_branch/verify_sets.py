"""Separate fixed-word search and value calculation on a diagnostic subset."""
from score import inputs
import sys,itertools,subprocess,json
from pathlib import Path
from collections import defaultdict
from functools import cache
sys.path.insert(0,'../last_chance')
from make import emit,TYPES,poses
from proof import landings
from verify import Game,sim
shapes=dict(poses())

def words(pool,k):
    if k==0:
        yield ''
        return
    if not pool:pool=TYPES
    for c in pool:
        for rest in words(pool.replace(c,''),k-1):yield c+rest

def cases(n):
    for i in range(n):
        rows,end,run=inputs(i)
        for v in run['windows']:
            t,m,b,e,F,_,_,V,*_=v['summary']
            if b>42 or F>=V:continue
            o=rows[t]['observation']
            known=o['current']+''.join(o['next'])
            pool=''.join(c for c in TYPES if t%7==0 or c not in known[-(t%7):])
            bag=list(words(pool,3))
            assert len(bag)==b
            yield i,t,o,bag,known,v
            break

def jobs(n):
    for i,t,o,bag,known,_ in cases(n):
        g=o['garbage_rows']
        h=[(v^1023).bit_length()-1 for v in reversed(o['rows'][:g])]
        cap=o['rows'][g:]
        while cap and not cap[-1]:cap.pop()
        yield f'{i}_0',o['hold'],cap,h[:4],known
        for j,w in enumerate(bag,1):
            yield f'{i}_{j}',o['hold'],cap,h[:7],known+w

if __name__=='__main__' and sys.argv[1]=='inputs':
    emit(jobs(int(sys.argv[2])))

@cache
def starts(rows,g,p):
    e=Game(dict(rows=list(rows),garbage_rows=g))
    try:e.start(p)
    except AssertionError:return False
    return e.active_y==sim.PIECE_DEFS[e.active_piece_id]['spawn'][1]

@cache
def put(rows,g,left,action):
    p,r,x,y=action
    cells=tuple((g+y+i,j) for i,b in enumerate(shapes[p,r,x]) for j in range(10) if b>>j&1)
    if cells[-1][0]>=20 or not starts(rows,g,TYPES[p]):return None
    taps=landings(rows,g,TYPES[p],False).get(cells)
    if not taps:return None
    a=list(rows)
    for i,j in cells:
        assert 0<=i<20 and not a[i]>>j&1
        a[i]|=1<<j
    dug=a[:g].count(1023)
    assert dug==(y<0)
    target=min(left-dug,9 if 1023 not in a else max(3,g-dug)if dug else g)
    inc=target-g+dug
    kept=[r for r in a if r!=1023]+[0]*a.count(1023)
    if any(kept[20-inc:]):return None
    kept=kept[:20-inc]
    # The extra holes are all below the target.
    for _ in range(inc):kept.insert(0,1022 if kept[0]!=1022 else 1021)
    return tuple(kept),target,left-dug,taps

def valid(o,w,path):
    rows,g,left,r=tuple(o['rows']),o['garbage_rows'],o['remaining'],o['hold']
    for cur,step in zip(w,path):
        p=TYPES[step[0]]
        if not starts(rows,g,cur):return False
        if p!=cur:
            assert r==p
            r=cur
        result=put(rows,g,left,step)
        if not result:return False
        rows,g,left,taps=result
        if taps+(cur!=p)>40:return False
    return True

def pay(ways):
    # For a fixed first action and X, choose the second action that
    # maximizes the sum over Y of the largest covered Z set per third.
    def combine(input_map,how):
        bins=defaultdict(list)
        for k,v in input_map.items():bins[k[:-1]].append(v)
        return {k:how(v)for k,v in bins.items()}
    fixed=defaultdict(set)
    a=defaultdict(set)
    for path,w in ways:
        fixed[path[:6]].add(w)
        a[path[0],w[0],path[1],w[1],path[2]].add(w[2])
    mass={k:len(v) for k,v in a.items()}
    for how in [max,sum,max,sum,max]:mass=combine(mass,how)
    return [max(map(len,fixed.values()),default=0),mass.get((),0)]

def parse(file):
    d={}
    for row in open(file):
        if row.startswith('B '):key=row.split()[1];paths=[]
        if row.startswith('R '):
            flat=list(map(int,row.split()[1:]))
            paths.append(tuple(tuple(flat[i:i+4])for i in range(0,len(flat),4)))
        if row.startswith('E '):
            _,k,_,n,finished,*_=row.split()
            assert k==key and finished=='1' and len(paths)==int(n)and k not in d
            d[k]=paths
    return d

def test(n,f):
    src=parse(f)
    for i,t,o,bag,known,v in cases(n):
        sizes=0
        def feasible(j,w):
            nonlocal sizes
            a=src.pop(f'{i}_{j}')
            sizes+=len(a)
            return [p for p in a if valid(o,known+w,p)]
        # The first legal route in length order certifies the fourth time.
        fourth=src.pop(f'{i}_0')
        sizes+=len(fourth)
        earliest=next(len(p)for p in sorted(fourth,key=len) if valid(o,known,p))
        ways=[(p,w)for j,w in enumerate(bag,1) for p in feasible(j,w)]
        early=[(p,w)for p,w in ways if sum(s[3]==-1 for s in p[:earliest])==4]
        vals=[earliest-4,*pay(ways),*pay(early)]
        expected=[v['summary'][j]for j in [3,4,7,10,13]]
        assert expected==vals,(i,expected,vals)
        print(i,t,len(bag),sizes,len(ways),*vals,flush=True)
        for fcache in (landings,starts,put):fcache.cache_clear()
    assert not src

if __name__=='__main__' and sys.argv[1]=='check':test(int(sys.argv[2]),sys.argv[3])
