"""Non-anticipating coverage vs a union of per-word routes."""
from source import *
from functools import reduce,lru_cache
from operator import or_
def union(seq):return reduce(or_,seq,0)
def bits(mask):
    while mask:
        b=mask&-mask
        yield b
        mask^=b
def maximal(values):
    keep=[]
    for x in sorted(set(values),key=lambda v:(-v.bit_count(),v)):
        if x and not any(x&y==x for y in keep):keep.append(x)
    return keep

def extract(z,table,fast=False):
    stat,ids,paths=table
    mask={s:sum(1<<i for i,w in enumerate(z['words']) if w.startswith(s))
          for s in {w[:j] for w in z['words'] for j in range(len(w)+1)}}
    blocks={q:m for q,m in mask.items() if len(q)==1}
    assert union(blocks.values())==mask['']
    best=[0]*3
    for (_,w),p in paths:best[len(w) if z['left']==6 else len(p)-5]|=mask[w]
    # On five rows lengths 5 and 6 use no hidden source.
    best[2]&=~(best[1]|best[0]);best[1]&=~best[0]
    d=collections.defaultdict(int)
    for ((a,b,e),w),p in paths:
        assert len(w)==max(len(p)-6,0)
        m=mask[w]
        if fast:m&=best[len(p)-z['left']]
        if m:d[a,b,e]|=m
    assert union(d.values())==union(best)
    return dict(sorted(blocks.items())),dict(d),best

def precompute(d):
    # By first action, then second action, then physical exit.
    F={};O={}
    for (a,b,e),m in d.items():
        F.setdefault(a,{}).setdefault(b,{})[e]=m
        O[e]=O.get(e,0)|m
    return F,O

def evaluate(F,B,allowed=None):
    best=0
    for a,bs in F.items():
        choices=[union(v for e,v in c.items() if allowed is None or e in allowed)for c in bs.values()]
        val=sum(max((q&m).bit_count() for m in choices) for q in B.values())
        best=max(best,val)
    return best

def scan(z,T,fast=False):
    B,d,best=extract(z,T,fast)
    F,O=precompute(d)
    W=union(O.values())
    if not W:return [0]*9
    maximal_masks=set(maximal(O.values()))
    proper={e for e,m in O.items() if m in maximal_masks}
    F1={}
    for (a,b,e),m in d.items():
        F1.setdefault((e,a),{})[b]=m
    one=max(sum(max((q&m).bit_count() for m in cs.values()) for q in B.values()) for cs in F1.values())
    score=evaluate(F,B)
    oracle=W.bit_count()
    return [oracle,score,one,len(O),len(proper),len(maximal_masks),evaluate(F,B,proper),max(v.bit_count() for v in O.values()),len(F)]

def walk():
    c=[collections.Counter(),collections.Counter()]
    interesting=[]
    with open('target/summary','w') as out:
        for i,(z,T) in enumerate(zip(read('input'),read('input.result'),strict=True)):
            records=[]
            for j in [0,1]:
                u=scan(z,T,j)
                o,v,one,n,nn,nm,s,m,actions=u
                records.append(u)
                c[j].update(roots=1,positive=o>0,oracle_gap=o>v,multi=v>one,strict_loss=s<v,single_loss=one<m,links=T[0][-1],exits=n,maximal=nn)
                if o>v or s<v or one<v or one<m:
                    interesting.append((i,z['id'],j,len(z['words']),z['cross'],u))
            dump(out,records)
    for j in (0,1):print(j,dict(c[j]))
    for r in interesting:print(*r)
if __name__=='__main__':walk()
