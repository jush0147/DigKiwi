"""Pair sufficiency, minimum leaf certificates and exact score substitution."""
from trees import *
import csv
from functools import cache
import numpy as np

# Zero-based old-route indices omitted from the reduced formulas.
OMIT={546:list(range(179,187)),3425:[27],3426:[4]}

def hole_pairs(t):
    return [10*r+s for r in range(10) for s in range(10) if int(t.case[1][-1])!=r!=s]

def equivalent(t,red):
    assert set(t.exits)==set(red.exits)
    assert not certify(red)
    link={e:red.exits[key] for key,e in t.exits.items()}
    # Only endpoint pairs incident with a removed route can have changed.
    for x in t.ids:
        if len(t.ids[x])==len(red.ids[link[x]]):continue
        for y in t.ids:
            if x==y:continue
            a,b=t.joint(t.ids[x],t.ids[y])
            c,d=red.joint(red.ids[link[x]],red.ids[link[y]])
            assert all((w<a or h<b)==(w<c or h<d) for w in t.ws for h in range(3))

def packing(i,t,out):
    # For every multiple-history endpoint, pack one induced P4 per world.
    # Keep the other three endpoint labels private to this construction.
    used=set()
    taken=set()
    size=0
    for e,ids in t.ids.items():
        if len(ids)==1:continue
        a,b=ids
        u=t.root
        for p,q in zip(t.hist[a],t.hist[b]):
            if p!=q:break
            u=u.actions[p]
        left,right=u.actions[p],u.actions[q]
        pool=lambda M:sorted(d for d in M if d not in used and len(t.ids[d])==1)
        x=pool(left.ends)[0]
        y,z=pool(right.ends)[:2]
        assert left.h==right.h==u.h+1
        used.update([e,x,y,z])
        def compatible(p,q):
            w,r,a=p
            v,s,b=q
            m,n=t.joint(t.ids[a],t.ids[b])
            return w[:m]!=v[:m] or r[:n]!=s[:n]
        xy=hole_pairs(t)
        for w in t.words:
            for k,j in enumerate(xy):
                other=xy[((k//9+1)%9)*9+k%9] if u.h==0 else xy[k//9*9+(k+1)%9]
                r,s=f'{j:02}',f'{other:02}'
                vertices=[(w,s,x),(w,r,e),(w,s,y),(w,r,z)]
                assert not taken.intersection(vertices)
                taken.update(vertices)
                for l,m in combinations(range(4),2):
                    assert compatible(vertices[l],vertices[m])==(m==l+1)
                    assert t.possible([vertices[l],vertices[m]])==(m==l+1)
                print(json.dumps([i,vertices],separators=(',',':')),file=out)
                size+=1
        print('packed R',i,'duplicated exit',e,'private',x,y,z,'permutation axis',u.h)
    assert size==(len(t.hist)-len(t.ids))*81*len(t.words)
    return size

def payoff(t):
    # One nonnegative bit per exit/world for the immediate two-hole objective.
    xy=hole_pairs(t)
    raw=b''.join(m.to_bytes(13,'little') for v in t.pay for m in v)
    return np.unpackbits(np.frombuffer(raw,dtype=np.uint8),bitorder='little').reshape(
        len(t.ids),len(t.words),104)[:,:,xy].reshape(len(t.ids),-1).astype(np.int32)

def value(t,a):
    # Array evaluation of the symbolic max/sum formula. Child blocks are in lexicographic order.
    @cache
    def ranks(w,h):
        return [(v[:w],f'{xy:02}'[:h]) for v in t.words for xy in hole_pairs(t)]
    @cache
    def push(w,h,m,n):
        key=(w,h)
        order=list(dict.fromkeys(ranks(w,h)))
        small=list(dict.fromkeys(ranks(m,n)))
        block={z:j for j,z in enumerate(order)}
        return np.array([block[v[:w],y[:h]] for v,y in small])
    def solve(u):
        if (u.w,u.h)==(len(t.words[0]),2):return a[sorted(u.ends)].max(axis=0)
        best=None
        for v in u.actions.values():
            y=solve(v)
            if (u.w,u.h)!=(v.w,v.h):
                idx=push(u.w,u.h,v.w,v.h)
                q=np.zeros(idx[-1]+1,dtype=np.int64)
                np.add.at(q,idx,y)
                y=q
            best=y if best is None else np.maximum(best,y)
        return best
    return int(solve(t.root)[0])

def direct(t):
    # World lists instead of vector projection. Ignore zero worlds for this binary test.
    all_pairs=hole_pairs(t)
    worlds=[(j,p) for j in range(len(t.words)) for p in all_pairs
            if any((row[j]>>p)&1 for row in t.pay)]
    def solve(paths,worlds,n):
        if not worlds:return 0
        if len(paths)==1:
            arr=t.pay[t.labels[paths[0]]]
            return sum((arr[j]>>p)&1 for j,p in worlds)
        options=defaultdict(list)
        for i in paths:options[t.hist[i][n]].append(i)
        vals=[]
        for action,ids in options.items():
            h=sum(int(a[1]) for a in t.hist[ids[0]][:n+1])+action[3]-len(t.case[1])
            groups=defaultdict(list)
            for j,p in worlds:
                groups[t.words[j][:n+1],f'{p:02}'[:h]].append((j,p))
            vals.append(sum(solve(ids,ws,n+1) for ws in groups.values()))
        return max(vals)
    return solve(list(range(len(t.hist))),worlds,0)

def study(i,c,n,r,out):
    g=len(c[1])
    t=Tree(c,r)
    count=81*len(t.words)
    result=dict(i=i,g=g,calls=n,worlds=count,paths=len(r),exits=len(t.exits),
                distinct=len(t.exits)*count,raw=len(r)*count,lower=0,minimum=0,P4=0,
                oracle=0,live=0,common=0)
    if not r:return result
    assert not certify(t)
    red=t
    if i in OMIT:
        red=Tree(c,[a for j,a in enumerate(r) if j not in OMIT[i]])
        equivalent(t,red)
    size=packing(i,red,out) if len(red.ids)<len(red.hist) else 0
    result.update(lower=len(red.ids)*count+size,minimum=len(red.hist)*count,P4=size)
    assert result['lower']==result['minimum']
    if any(any(v) for v in t.pay):
        a=payoff(t)
        live=value(red,payoff(red))
        full=int(a.max(axis=0).sum())
        shared=int(a.sum(axis=1).max())
        assert shared<=live<=full
        assert live==value(t,a)==direct(t)
        result.update(live=live,oracle=full,common=shared)
    return result

def report(data):
    from fractions import Fraction
    for g in (0,3,4,5):
        rs=[r for r in data if not g or r['g']==g]
        print('g',g,'total',len(rs),'old feasible',sum(r['paths']>0 for r in rs),
              'multiple exits',sum(r['exits']>1 for r in rs),
              'coalescence roots',sum(r['paths']>r['exits'] for r in rs))
        for k in ('paths','exits','calls','distinct','raw','minimum','P4'):
            print(k,sum(r[k] for r in rs))
        for k in ('common','live','oracle'):
            print(k,'positive',sum(r[k]>0 for r in rs),'mean %',
              round(100*float(sum(Fraction(r[k],r['worlds']) for r in rs)/len(rs)),8))
        print('strict vs common',sum(r['live']>r['common'] for r in rs),
              'oracle vs strict',sum(r['oracle']>r['live'] for r in rs))
    for r in data:
        if r['raw']>r['distinct']:print('nonunique',r)

if __name__=='__main__':
    with open('target/pack','w') as out:
        d=[study(*z,out) for z in rows()]
    assert len(d)==3518 and d[-1]['i']==3517
    with open('target/roots.csv','w') as f:
        wr=csv.DictWriter(f,fieldnames=list(d[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(d)
    report(d[:-1])
    print('separate case11',d[-1])
