"""Compose tight bounds at each successive information cut, compare to exact Pareto policies."""
import json,csv
from collections import Counter,defaultdict
from functools import lru_cache
from data import records
from compile import T
from bounds import lower,upper
from digits import dense,valid

def tuples(v):
    return tuple(map(tuples,v)) if isinstance(v,list) else v

def pareto(points):
    best={}
    for c,y in points:best[c]=max(best.get(c,-1),y)
    kept=[]
    for c,y in sorted(best.items()):
        if not kept or kept[-1][1]<y:kept.append((c,y))
    return tuple(kept)

@lru_cache(50000)
def join(x,y):
    return pareto((a+b,u+v) for a,u in x for b,v in y)

@lru_cache(None)
def frozen(t,B):
    # Guaranteed and possible reward vs. budget. Invert the cost limits.
    return tuple(pareto((bound(t,B,k),k) for k in range(t[0]+1)) for bound in (upper,lower))

@lru_cache(70000)
def cuts(tree,B,d):
    if not d or len(B)==1:return frozen(T(tree),B)
    cap,arms=tree
    opts=[[(0,0),(B[0],cap)] for _ in range(2)]
    if not isinstance(arms,int):
        for arm in arms:
            prod=[((0,0),),((0,0),)]
            for child in arm:
                vals=cuts(child,B[1:],d-1)
                for j in range(2):prod[j]=join(prod[j],vals[j])
            for j in range(2):opts[j].extend(prod[j])
    return tuple(map(pareto,opts))

def signature(tree,d):
    if d==0:return T(tree)
    cap,arms=tree
    if isinstance(arms,int):return (cap,arms)
    return (cap,tuple(sorted(set(tuple(sorted((signature(h,d-1) for h in row),key=repr))
                                 for row in arms),key=repr)))

def inverse(f):
    v=[]
    for c,y in f:v.extend([c]*(y+1-len(v)))
    return v

def process():
    stats=[Counter() for _ in range(4)]
    unresolved=Counter()
    collision=defaultdict(dict)
    groups=defaultdict(set)
    first={}
    pair={}
    def collisions(name,key,obs):
        i,x,y,q,B,t,f=obs
        old=collision[name].get(key)
        if old:
            oi,ox,oy,oq,bb,ot,of=old
            for kind,fail in [('tail',of[-1][0]!=f[-1][0]),('curve',of!=f)]:
                if fail:
                    groups[name,kind].add(key)
                    diff=abs(f[-1][0]-of[-1][0]) if kind=='tail' else max(abs(a-b)for a,b in zip(inverse(f),inverse(of)))
                    left=(oi,ox,oy,oq,ot,of[-1])
                    right=(i,x,y,q,t,f[-1])
                    if (name,kind) not in first or diff>first[name,kind][0]:
                        first[name,kind]=(diff,left,right)
        else:collision[name][key]=obs
    with open('target/depth.csv','w') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow('id x y q N Y J cost depth min_cost max_cost curves_equal budgets_equal requests_equal'.split())
        for (key,B,t,f),(k,b,dt),(l,label) in zip(records(),map(json.loads,open('target/trees')),map(json.loads,open('target/labels')),strict=True):
            tree=tuples(dt)
            assert tuple(k)==tuple(l)==key and tuple(b)==B and T(tree)==t
            N=B[0]
            actual=dense(f,N)
            prev=None
            i,x,y,q=key
            obs=(i,x,y,q,B,t,f)
            for d in range(4):
                lo,hi=cuts(tree,B,d)
                s=stats[d]
                v,w=dense(lo,N),dense(hi,N)
                assert valid(v,B) and valid(w,B) and all(u<=z<=r for u,z,r in zip(v,actual,w))
                if prev is not None:
                    a,g=prev
                    assert all(m<=h<=j<=k for m,h,j,k in zip(a,v,w,g))
                prev=v,w
                L,U=hi[-1][0],lo[-1][0]
                complete=lo==hi
                nb=sum(a==b for a,b in zip(v,w))
                nr=sum(a==b for a,b in zip(inverse(lo)[t[-1]+1:],inverse(hi)[t[-1]+1:]))
                assert L<=f[-1][0]<=U
                s.update(groups=1,curves=complete,end=L==U,budgets=nb,targets=nr,
                         lower=L==f[-1][0],upper=U==f[-1][0],width=U-L,
                         curves_low=hi==f,curves_high=lo==f)
                writer.writerow([*key,N,t[0],t[-1],f[-1][0],d,L,U,int(complete),nb,nr])
                if not complete:unresolved[d,len(B)-1]+=1
                if d<=2:collisions('unlabeled'+str(d),(B,signature(tree,d)),obs)
            assert lo==hi==f
            # Same root, x and q. Any omitted legal move has zero Y everywhere, and its C feasibility
            # is independent of y. Include the actual move identities and actual next-letter labels.
            sig=json.dumps(label,sort_keys=True,separators=(',',':'))
            collisions('labeled1',(i,x,q,sig),obs)
            if i in (1097,1608) and t==(20,20,0,0,0) and y==2 and q=='L':pair[key]=label
    for d,s in enumerate(stats):print('depth',d,dict(s))
    print('unresolved by depth,m',sorted(unresolved.items()))
    print('different signatures',[(k,len(v)) for k,v in collision.items()])
    print('collision classes',[(k,len(v)) for k,v in groups.items()])
    print('examples',first)
    print('held pair',pair)
    print('joins',join.cache_info())
if __name__=='__main__':process()
