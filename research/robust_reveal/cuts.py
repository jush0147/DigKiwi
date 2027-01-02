"""Find a minimum first-move menu and a minimum early-S alphabet, with certificates."""
from itertools import combinations
from functools import reduce,cache
from compile_tree import build,FULL,DEFER

def rule(worlds,part):
    # All coarsenings on just these column pairs inherit the incompatibility.
    letters=sorted({w[2]for w in worlds})
    return tuple((a,b)for a,b in combinations(letters,2)if any(m>>a&1 and m>>b&1 for m in part))

def code(part):
    return ''.join(str(next(i for i,m in enumerate(part)if m>>j&1))for j in range(10))

def choose(n,cuts,cap,k):
    # Separate classes with a restricted-growth string. For each remaining
    # unseparated constraint one of its supporting moves must be kept.
    @cache
    def hit(rows,budget):
        if not rows:return 0
        if not budget or not rows[0]:return None
        a=rows[0]
        while a:
            bit=a&-a
            z=hit(tuple(r for r in rows if not r&bit),budget-1)
            if z is not None:return bit|z
            a-=bit
        return None
    @cache
    def menu(rows):
        return hit(tuple(sorted(rows,key=lambda x:(x.bit_count(),x))),cap)
    degree=[0]*10
    for edges,moves in cuts:
        for i,j in edges:degree[i]+=1;degree[j]+=1
    order=sorted(range(10),key=lambda j:-degree[j])
    labels=[-1]*10
    def search(t,c,rows,live):
        result=menu(rows)
        if result is None:return None
        if not live or t==10:
            part=[0]*max(1,c)
            for i,x in enumerate(labels):part[max(0,x)]|=1<<i
            if cap==n:result=(1<<n)-1
            return tuple(part),result
        i=order[t]
        for x in range(min(c+1,k)):
            labels[i]=x
            nxt=[]
            extra=set()
            for pairs,m in live:
                pending=tuple((a,b)for a,b in pairs if min(labels[a],labels[b])<0)
                if any(labels[a]!=labels[b] and min(labels[a],labels[b])>=0 for a,b in pairs):continue
                if pending:nxt.append((pending,m))
                else:extra.add(m)
            answer=search(t+1,max(c,x+1),rows|extra,nxt)
            labels[i]=-1
            if answer is not None:return answer
        return None
    return search(0,0,frozenset(m for p,m in cuts if not p),[(p,m)for p,m in cuts if p])

def analyze(g,items,limit=600000,dual=False):
    if not items:return {}
    f,keys,solve=build(g,items,limit,dual)
    try:
        base=solve(FULL)
        n=len(keys)
        whole=(1<<n)-1
        union=lambda h,s:reduce(f.either,(v for j,v in enumerate(h)if s>>j&1),1)
        full=union(base,whole)
        low=union(solve(DEFER),whole)
        weight=lambda x:1 if x in(0,9)else 2
        mass=[weight(r)*weight(s)*272//(18-weight(r))for _,r,s,e in f.worlds]
        value=f.score(full,mass)
        d,mask=f.gap(full,low)
        data=dict(keys=keys,worlds=len(mass),counts=[str(f.count(x))for x in (low,full)],
                  full=value,low=f.score(low,mass),witness=f.pieces(mask),core=len(f.nodes))
        cuts=[]
        evidence=[]
        @cache
        def heads(part):return solve(part)
        def test(part,menu):
            h=heads(part)
            other=union(h,menu)
            if other==full:return True
            cost,required=f.gap(full,other)
            assert required and cost==required.bit_count()
            moves=sum(1<<j for j,id in enumerate(h)if f.win(id,required))
            w=f.pieces(required)
            pairs=rule(w,part)
            assert not moves&menu and (pairs or moves) and (pairs,moves)not in cuts
            cuts.append((pairs,moves))
            evidence.append([code(part),moves,w])
            return False
        # First use exact labels to obtain constraints applying to all maps.
        for a in range(1,n+1):
            while (candidate:=choose(n,cuts,a,10)):
                if test(FULL,candidate[1]):break
            if candidate:break
        assert candidate
        data.update(a=a,menu=candidate[1])
        assert candidate[1].bit_count()==a
        def find(cap,start):
            for k in range(start,11):
                while (p:=choose(n,cuts,cap,k)):
                    if test(*p):return k,code(p[0]),p[1]
            raise AssertionError('exact labels with a minimum menu must work')
        k,labels,_=find(n,1)
        joint,plan,subset=find(a,k)
        assert k<=joint and subset.bit_count()==a
        data.update(k=k,labels=labels,joint=joint,plan=plan,subset=subset,
                    nodes=len(f.nodes),maps=heads.cache_info().misses,cuts=evidence)
        return data
    finally:f.free()
