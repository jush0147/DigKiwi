"""Separate simulator for every winning word plus exhaustive incumbent check."""
from game_data import games,src
from collections import Counter
from pathlib import Path
from functools import cache
import sys,json
sys.path.insert(0,'../o_choice')
from witness import holes,TYPES,placements,advance
from proof import landings,shape
from verify import Game,sim
from check import ids
sys.path.insert(0,'../late_branch')
from second_check import replay

def words(o):
    q=o['current']+''.join(o['next'])
    # With occupied Hold, the tape has advanced by locked+1 before Current.
    k=o['locked']%7
    used=q[-k:] if k else ''
    assert len(set(used))==k
    pool=[p for p in TYPES if p not in used]
    return [x+y for x in pool for y in (TYPES if len(pool)==1 else pool) if len(pool)==1 or y!=x]

def checkstep(a,b,s,keys):
    p,r,x,y=s
    assert TYPES[p]==(a['hold']if keys[0]=='Hold'else a['current'])
    g=a['remaining']
    rows=list(a['rows'])
    for l,m in enumerate(shape[p,r,x]):
        z=g+y+l
        assert 0<=z<20 and not rows[z]&m
        rows[z]|=m
    assert sum(v==1023 for v in rows[:g])==int(y==-1)==g-b['remaining']
    assert [v for v in rows if v!=1023]+[0]*rows.count(1023)==b['rows']

def test_scripts(o,p,tot):
    bag=p['bag']
    assert words(o)==bag
    lengths=[]
    for w,route in zip(bag,p['plan'],strict=True):
        x=w[0]
        suffix=p['afterXY'][w]
        assert bool(suffix)==bool(route)
        if not route:
            lengths.append(p['h']+1)
            continue
        script=[p['firstKeys'],p['afterX'][x],*suffix]
        assert len(route)==len(script)<=p['h']
        assert '/'.join(map(str,route[0]))==p['first']
        q=o['current']+''.join(o['next'])+w+TYPES
        a=o
        for j,(s,k)in enumerate(zip(route,script)):
            b=advance(a,k,q[j:],holes(a))
            checkstep(a,b,s,k)
            a=b
            tot['witnessLocks']+=1
        assert a['remaining']==0 and not any(a['rows'][15:])
        lengths.append(len(route))
        tot['witnesses']+=1
    assert p['full']==all(p['plan'])
    assert all(b>=n for b,n in zip(p['base'],lengths,strict=True))
    assert sum(p['base'])-sum(lengths)==p['total']>0
    return lengths

def incumbent(o,keys,bag,L):
    # Apply the real first input instead of decoding the normalized proposal.
    q=o['current']+''.join(o['next'])
    a=advance(o,keys,q+bag[0],holes(o))
    H=holes(a)
    cap=a['rows'][a['remaining']:]
    while cap and not cap[-1]:cap.pop()
    geo=[L+1]*len(bag)
    exact=geo[:]
    stack=[]
    count=Counter()
    @cache
    def can(board,depth,c,move):
        p,rot,x,y=move
        g=len(H)-depth
        if g+len(board)>20:return False
        rows=tuple([1023^(1<<j)for j in reversed(H[depth:])]+list(board)+[0]*(20-g-len(board)))
        target=tuple((g+y+i,j)for i,b in enumerate(shape[p,rot,x])for j in range(10)if b>>j&1)
        if target[-1][0]>=20:return False
        # The stored checks here only use entries below the spawn region.
        for name in {c,TYPES[p]}:
            e=Game(dict(rows=rows,garbage_rows=g))
            e.start(name)
            assert e.active_y==sim.PIECE_DEFS[ids[name]]['spawn'][1]
        return landings(rows,g,TYPES[p],False).get(target,100)+int(c!=TYPES[p])<=40
    def dfs(board,d,t,r,indices):
        count['states']+=1
        if d==len(H):
            count['routes']+=1
            for i in indices:geo[i]=min(t,geo[i])
            if any(exact[j]>t for j in indices) and all(can(*s)for s in stack):
                for j in indices:exact[j]=min(exact[j],t)
            return
        spare=L-t-(len(H)-d)
        if spare<0:return
        # Even with teleportation, each blocked lowest row must be filled.
        if board and board[0]>>H[d]&1 and 10-board[0].bit_count()>4*spare:return
        by={}
        for j in indices:by.setdefault((q+bag[j])[t],[]).append(j)
        for c,subset in by.items():
            for p,left in sorted({(c,r),(r,c)}):
                for dig in range(int(not spare),2):
                    for child,action in placements(board,H[d],p,dig):
                        stack.append((board,d,c,action))
                        dfs(child,d+dig,t+1,left,subset)
                        stack.pop()
    dfs(tuple(cap),0,1,a['hold'],list(range(len(bag))))
    can.cache_clear()
    landings.cache_clear()
    return exact,geo,count

def main(folder,indices):
    tot=Counter()
    records=[]
    for i,s,tr,end,data in games(folder,indices):
        orig=[(v['observation'],v['decision']['inputs'])for v in tr]
        q,gar={},{}
        tot['baselineLocks']+=replay(orig,100-end['cleared'],q,gar)
        assert all(len(set(q[j]for j in range(k,min(k+7,len(q)))))==min(7,len(q)-k)for k in range(0,len(q),7))
        assert all(gar[j]!=gar[j-1]for j in range(1,len(gar)))
        tot['starts']+=1
        for v in data:
            t=v['t']
            a,k=orig[t]
            for p in v['certs']:
                tot['certificates']+=1
                costs=test_scripts(a,p,tot)
                w=p['actual']
                assert w==q[t+7]+q[t+8]
                assert p['keys']==[p['firstKeys']]+([p['afterX'][w[0]]] if p['afterX'][w[0]]else [])+(p['afterXY'][w]or [])
                b=p['fork']
                fork=b['trace']
                assert [z[1]for z in fork[:len(p['keys'])]]==p['keys']
                assert fork[0][0]==a and len(fork)+t==b['pieces']
                tot['forkLocks']+=replay(orig[:t]+fork,b['remaining'],q.copy(),gar.copy())-t
                exact,geo,count=incumbent(a,k,p['bag'],p['h'])
                assert p['base']==exact,(i,t,p['h'],p['base'],exact)
                assert all(x<=y for x,y in zip(geo,exact))
                tot.update(count)
                tot['pairs']+=len(costs)
                tot['strictPairs']+=sum(x<y for x,y in zip(costs,exact))
                strong=all(x<=y for x,y in zip(costs,geo))
                tot['vsGeometry']+=int(strong)
                records.append(dict(i=i,t=t,h=p['h'],words=p['bag'],base=exact,relaxed=geo,
                                    certified=costs,actual=w,full=p['full'],counts=count))
    print(json.dumps(dict(summary=tot,certificates=records),indent=2))

if __name__=='__main__':
    if len(sys.argv)>1:main(Path(sys.argv[1]),[int(k)for k in sys.argv[2:]])
    else:main(src,None)
