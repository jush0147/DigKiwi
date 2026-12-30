"""Independently check supported landings, spawn, kicks, bag time and information."""
from reference import poses,TYPES
from archive import OUT
from verify import Game,advance,sim,ids
from itertools import permutations
from functools import cache
from collections import Counter,defaultdict,deque
import sys,json
from pathlib import Path

shape=dict(poses())
def points(p,r):
    for y,row in enumerate(sim.PIECE_DEFS[ids[p]]['blocks'][r]):
        for x,v in enumerate(row):
            if v:yield y,x

@cache
def landings(rows,g,p,gravity):
    e=Game(dict(rows=list(rows),garbage_rows=g))
    e.start(p)
    assert e.active_y==sim.PIECE_DEFS[ids[p]]['spawn'][1]
    q=deque([(e.active_x,e.active_y,0,0)])
    seen=set()
    out={}
    while q:
        x,y,r,d=q.popleft()
        if (x,y,r) in seen:continue
        seen.add((x,y,r))
        assert y>=-24
        h=y
        while not e.check_intersection(x,h+1,r):h+=1
        cells=tuple(sorted((19-h-i,x+j)for i,j in points(p,r)))
        out.setdefault(cells,d+1)
        if not gravity and d>=39:continue
        if gravity and y<h:q.append((x,y+1,r,d+1))
        if y<h:q.append((x,h,r,d+1))
        for dx in (-1,1):
            if not e.check_intersection(x+dx,y,r):q.append((x+dx,y,r,d+1))
        for dr in (1,-1,2):
            nr=(r+dr)%4
            for dx,dy in sim.PIECE_DEFS[ids[p]]['kicks'][r][dr]:
                if not e.check_intersection(x+dx,y-dy,nr):
                    q.append((x+dx,y-dy,nr,d+1))
                    break
    return out

def geometric(o,steps,gravity):
    g=o['remaining']
    assert g==o['garbage_rows']
    rows=o['rows'][:]
    for p,r,x,y in steps:
        masks=shape[p,r,x]
        target=tuple((g+y+i,j)for i,b in enumerate(masks)for j in range(10)if b>>j&1)
        assert len(target)==4
        if target[-1][0]>=20:return False
        cost=landings(tuple(rows),g,TYPES[p],gravity).get(target)
        if cost is None:return False
        if not gravity:assert cost<=39
        for i,j in target:
            assert 0<=i<20 and not(rows[i]>>j&1)
            rows[i]|=1<<j
        g-=rows[:g].count(1023)
        rows=[v for v in rows if v!=1023]+[0]*rows.count(1023)
    assert not g
    return True

def can_supply(o,steps,w):
    held=o['hold']
    for step,cur in zip(steps,o['current']+''.join(o['next'])+w):
        p=TYPES[step[0]]
        if p==cur:continue
        if p!=held:return False
        held=cur
    return True

def value(routes,bag):
    # Collapse the last unseen letter first. Sum its alternatives before
    # maximizing over the action which must be fixed across them.
    u=len(bag[0])
    layer={(s[:u],bag[j]):1 for s,ix in routes.items() for j in ix}
    for _ in range(u):
        totals=Counter()
        for (s,w),v in layer.items():totals[s,w[:-1]]+=v
        back=Counter()
        for (s,w),v in totals.items():back[s[:-1],w]=max(back[s[:-1],w],v)
        layer=back
    return sum(layer.values())

def replay_policies(e):
    p=e['problem']
    h=[(1023^a).bit_length()-1 for a in reversed(e['o']['rows'][:e['o']['remaining']])]
    n=0
    for move,entries in e['scripts'].items():
        seen={}
        assert len(entries)==len({v['j']for v in entries})==next(x[1]for x in e['first']if x[0]==move)
        for v in entries:
            s=e['o']
            w=p['bag'][v['j']]
            q=s['current']+''.join(s['next'])+w+TYPES
            steps=p['list'][v['i']]['steps']
            assert v['j'] in p['list'][v['i']]['indices']
            assert '/'.join(map(str,steps[0]))==move
            for t,(keys,step)in enumerate(zip(v['keys'],steps,strict=True)):
                assert seen.setdefault((t,w[:t]),keys)==keys
                assert TYPES[step[0]]==(s['hold']if keys[0]=='Hold'else s['current'])
                s=advance(s,keys,q[t:],h[len(h)-s['remaining']:])
                n+=1
            assert not s['remaining'] and len(steps)<=p['L']
    return n

def parse(f):
    groups={}
    for line in f.read_text().splitlines():
        a=line.split()
        if a[0]=='B':
            k=a[1]
            groups[k]=[]
        elif a[0]=='R':
            assert len(a)%4==1
            groups[k].append(tuple(tuple(map(int,a[j:j+4]))for j in range(1,len(a),4)))
        else:
            assert a[0]=='E'and k==a[1]and len(groups[k])==int(a[3])and a[4]=='1'
    return groups

def check(folder):
    candidates=parse(folder/'relaxed.txt')
    checks=[]
    for e in json.loads((folder/'cases.json').read_bytes()):
        k=e['name']+str(e['t'])
        p=e['problem']
        check=dict(case=k,replays=replay_policies(e))
        checks.append(check)
        if k not in candidates:continue
        o=e['o']
        pool=p['pool']
        if p['u']:
            n=o['locked']%7
            shown=(o['current']+''.join(o['next']))[6-n:]
            assert set(pool)==set(TYPES)-set(shown)
        bag=[''.join(w)for w in permutations(pool,p['u'])]
        assert bag==p['bag']
        matches={}
        gravity=set()
        for s in candidates[k]:
            if geometric(o,s,True):gravity.add(s)
            if geometric(o,s,False):
                ix=[j for j,w in enumerate(bag)if can_supply(o,s,w)]
                if ix:matches[s]=ix
        reference={tuple(map(tuple,v['steps'])):v['indices']for v in p['list']}
        assert matches==reference
        assert set(matches)<=gravity
        upper={s:[j for j,w in enumerate(bag)if can_supply(o,s,w)] for s in gravity}
        assert value(matches,bag)==e['best']
        check.update(supported=len(candidates[k]),legal=len(matches),gravityRoutes=len(gravity),
                     gravityBest=value(upper,bag))
    return checks

if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1])),indent=2))
