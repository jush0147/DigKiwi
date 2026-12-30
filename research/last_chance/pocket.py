"""All potential last entries into the S pocket, even out-of-order kicks."""
from rotations import prepare
from itertools import combinations
import json

cap=[1017,61,15]
poses,moves=prepare('S')
def points(r,y,x):
    return tuple((a+y,b+x)for a,b in poses[r])
target=points(1,-1,1)
def entry():
    for r in range(4):
        if points(r,-1,1)!=target:continue
        for name,dy,dx in [('fall',1,0),('left',0,1),('right',0,-1)]:
            yield r,name,r,-1+dy,1+dx
        for i,shifts in moves[r]:
            for j,(dy,dx)in enumerate(shifts):
                yield r,'kick'+str(j+1),i,-1-dy,1-dx

def describe():
    candidates=[]
    blockers=[]
    for r,m,i,y,x in entry():
        c=points(i,y,x)
        if c==target:reason='self'
        elif any(j<0 or j>9 or a< -1 or (a==-1 and j!=2)for a,j in c):reason='wall or garbage'
        else:
            hits=[(a,j)for a,j in c if 0<=a<len(cap)and cap[a]>>j&1]
            blockers.append(set(hits))
            reason=hits
        candidates.append(dict(to=r,action=m,prior=[i,y,x],cells=c,excluded=reason))
    cells=sorted(set.union(*blockers))
    minimal=[]
    for count in range(1,len(cells)+1):
        minimal=[v for v in combinations(cells,count)if all(b.intersection(v)for b in blockers)]
        if minimal:break
    return dict(target=target,candidates=candidates,minimum= minimal)
if __name__=='__main__': print(json.dumps(describe(),indent=2))
