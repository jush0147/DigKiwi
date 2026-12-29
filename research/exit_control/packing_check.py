"""Retain the original row identity of each real lock and test every local exclusion."""
from packing import *
from register_exits import src
import random,subprocess
from itertools import combinations

def check_graphs():
    rng=random.Random(125126)
    for i in range(800):
        n=i%12+1
        adj=[rng.randrange(1<<j)for j in range(n)]
        slots=[rng.randrange(1<<(i%6))for j in range(n)]
        best=0
        for mask in range(1,1<<n):
            use=0
            left=mask
            while left:
                j=left.bit_length()-1
                left^=1<<j
                if left&~adj[j]:break
                use|=slots[j]
            else:best=max(best,mask.bit_count()-use.bit_count())
        assert packing(adj,slots,0)[0]==best
    return 800

def run():
    stats=Counter(graphs=check_graphs())
    footprints=json.loads(subprocess.check_output(['node',HERE/'placements.mjs',src]))
    for i in range(N):
        _,_,_,records,_=load(i)
        # Build the row history of the entire game once, indexing by lifetime.
        alive=list(range(200))
        previous={}
        history=[]
        for r,points in zip(records,footprints[i],strict=True):
            o=r['observation']
            cap=position(o)
            assert all(previous.get(v,0)==m for v,m in zip(alive,cap+(0,)))
            holes_now=holes(o)
            hits=[(alive[y],x)for y,x in points if y>=0]
            dig=len(hits)==3
            if dig:assert [-1,holes_now[0]]in points
            history.append((alive.copy(),dig,hits))
            for y,x in hits:
                assert not previous.get(y,0)>>x&1
                previous[y]=previous.get(y,0)|(1<<x)
            alive=[v for v in alive if previous.get(v)!=1023]
        for t,r in enumerate(records):
            base=history[t][0]
            rank={v:j for j,v in enumerate(base)}
            o=r['observation']
            a=position(o)+(0,)*200
            h=holes(o)
            z=list(floors(a,h))
            j=0
            for active,dig,hits in history[t:]:
                placed=sorted((rank[v],x) for v,x in hits)
                for (y,x),(r,u) in combinations(placed,2):
                    assert not conflict(a,y,x,r,u)
                    stats['pair_checks']+=1
                if dig:
                    first=z[j][0]
                    assert rank[active[0]]>=first
                    stats['floors']+=1
                    for y,x in placed:
                        assert (access(a,h[j],first,y)>>x)&1
                        stats['dig_cells']+=1
                    j+=1
                    if j==len(h):break
            assert j==len(h)
    print(json.dumps(stats,indent=2))

if __name__=='__main__':run()
