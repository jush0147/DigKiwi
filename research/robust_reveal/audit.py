"""Second compilation from complete observation histories, including the actual label.
N-ary reverse-order family operations. No projection or counterexample search reused.
"""
from itertools import combinations
from reprice import memo as cache
from collections import Counter
from pathlib import Path
import sys,json,gzip
from records import games
sys.path.insert(0,'../hidden_price')
from validate import words,holes,replay

def atoms(items,dual):
    fields=['mask','early'] if dual else ['mask']
    return sorted({(z['w'],z['R'],s,e)for z in items for s in range(10)
                   for e,key in enumerate(fields)if z[key]>>s&1})

def history(items,g,worlds):
    ids={w:i for i,w in enumerate(worlds)}
    # Each row stands for one successful action sequence through the decision
    # just before passive disclosure, plus one actual (word,R,S) scenario.
    rows=set()
    for z in items:
        w,r=z['w'],z['R']
        path=[]
        for j,m in enumerate(z['stem'],1):
            path.append((m,w[:j],r if j>=z['jR']else None,j>=z['jS']))
            if sum(a[0]%32==0 for a in path)==g-1:break
        assert path[-1][3] and path[-1][1]==w
        for s in range(10):
            idx=ids.get((w,r,s,0))
            if idx is None or not z['mask']>>s&1:continue
            v=1<<idx
            if z['early']>>s&1 and (w,r,s,1) in ids:v |= 1<<ids[w,r,s,1]
            rows.add((tuple(path),s,v))
    def make(code,select=-1):
        root={}
        for steps,s,u in rows:
            if not u&select:continue
            t=root
            for m,w,r,seen in steps:
                t=t.setdefault(m,{}).setdefault((w,r,code[s]if seen else None),{})
            t[None]=t.get(None,0)|(u&select)
        return root
    return make

def tables():
    # Node zero is {empty}. Existing variables ordered largest first.
    nodes=[(-1,0,0)]
    index={}
    def link(i,l,h):
        key=i,l,h
        if key not in index:
            index[key]=len(nodes)
            nodes.append(key)
        return index[key]
    @cache
    def chain(x):
        if x==0:return 0
        v=x.bit_length()-1
        z=chain(x-(1<<v))
        return link(v,z,z)
    def combine(sub,each):
        return apply(tuple(sorted(j for j in set(sub)if j)),each)
    @cache
    def apply(sub,each):
        if not sub:return 0
        if len(sub)==1:return sub[0]
        var=max(nodes[j][0]for j in sub)
        lo,hi=[],[]
        for j in sub:
            v,l,h=nodes[j]
            if v==var:
                lo.append(l)
                hi.append(h)
            else:
                lo.append(j)
                if each:hi.append(j)
        return link(var,combine(lo,each),combine(hi,each))
    def build(t):
        if None in t:return chain(t[None])
        return combine((combine((build(c)for c in v.values()),True)for v in t.values()),False)
    @cache
    def count(z):
        if not z:return 1
        i,l,h=nodes[z]
        return count(l)+count(h)
    @cache
    def gap(a,b):
        if a==b or a==0:return 100000
        i,l,h=nodes[a]
        j,x,y=nodes[b]
        if i>j:return 1
        if j>i:return gap(a,x)
        return min(gap(l,x),1+gap(h,y))
    def witness(a,b):
        assert gap(a,b)<100000
        i,l,h=nodes[a]
        j,x,y=nodes[b]
        if i>j:return 1<<i
        if j>i:return witness(a,x)
        if gap(a,b)==gap(l,x):return witness(l,x)
        return (1<<i)|witness(h,y)
    gap.witness=witness
    return build,count,gap

def scalar(t):
    if None in t:return t[None].bit_count()
    return max([0]+[sum(map(scalar,br.values()))for br in t.values()])

def partitions(n):
    # Restricted growth in natural column order, independent of cut ordering.
    def rec(s,size):
        if len(s)==10:yield s
        else:
            for j in range(min(size+1,n)):
                yield from rec(s+str(j),max(size,j+1))
    if n:yield from rec('0',1)

@cache
def possible(rows,cap):
    if not rows:return True
    if not cap or 0 in rows:return False
    x=min(rows,key=int.bit_count)
    while x:
        bit=x&-x
        if possible(frozenset(r for r in rows if not r&bit),cap-1):return True
        x-=bit
    return False

def check(g,items,res,dual):
    assert res
    keys=res['keys']
    W=atoms(items,dual)
    assert len(W)==res['worlds']
    ids={w:i for i,w in enumerate(W)}
    history_for=history(items,g,W)
    build,count,gap=tables()
    @cache
    def family(code,menu):
        m=history_for(code)
        return build({a:m[a]for j,a in enumerate(keys)if menu>>j&1})
    all_moves=(1<<len(keys))-1
    exact='0123456789'
    full=family(exact,all_moves)
    delayed=family('0000000000',all_moves)
    assert [count(delayed),count(full)]==list(map(int,res['counts']))
    assert (full==delayed)==(not res['witness'])
    a,k,j=res['a'],res['k'],res['joint']
    assert res['subset'].bit_count()==res['menu'].bit_count()==a
    assert len(set(res['labels']))==k and len(set(res['plan']))==j
    assert family(exact,res['menu'])==family(res['labels'],all_moves)==family(res['plan'],res['subset'])==full
    constraints=[]
    def demand(w):
        return sum(1<<ids[tuple(x)]for x in w)
    if res['witness']:
        w=res['witness']
        assert gap(full,delayed)==len(w)
        assert scalar(history_for(exact,demand(w)))==len(w)
        assert scalar(history_for('0000000000',demand(w)))==len(w)-1
    for labels,moves,w in res['cuts']:
        selected=demand(w)
        sub=history_for(labels,selected)
        assert scalar(history_for(exact,selected))==len(w)
        mask=sum(1<<i for i,m in enumerate(keys)if m in sub and scalar({m:sub[m]})==len(w))
        assert mask==moves
        cols=sorted(set(y[2]for y in w))
        edges=[(x,y) for x,y in combinations(cols,2)if labels[x]==labels[y]]
        constraints.append((edges,mask))
    if a>1:assert not possible(frozenset(m for e,m in constraints if not e),a-1)
    for p in partitions(j-1):
        require=frozenset(m for e,m in constraints if all(p[x]==p[y] for x,y in e))
        if len(set(p))<k:assert 0 in require
        assert not possible(require,a)

if __name__=='__main__':
    folder=Path(sys.argv[1])
    data=map(json.loads,gzip.open(folder/'scores.jsonl.gz'))
    stats=Counter()
    for i,end,obs,queries in games():
        q,h={},{}
        stats['games']+=1
        stats['locks']+=replay(obs,100-end['cleared'],q,h)
        assert all(h[j]!=h[j-1]for j in range(1,len(h)))
        assert all(len(set(q[k]for k in range(j,min(j+7,len(q)))))==min(7,len(q)-j)for j in range(0,len(q),7))
        for t in queries:
            z=json.loads(next(sys.stdin))
            row=next(data)
            assert z['t']==row['t']==t['t'] and z['i']==row['i']==i
            o=obs[t['t']][0]
            W=set(words(o))
            last=holes(o)[t['g']-1]
            for x in z['items']:
                assert x['w']in W and x['R']!=last and not x['mask']>>x['R']&1
            stats['windows']+=1
            stats['paths']+=z['paths']
            if not z['items']:
                assert row['loose']==row['both']=={}
                continue
            for name in ['loose','both']:
                v=row[name]
                if v is None:
                    stats['unresolved']+=1
                    continue
                if name=='both' and t['best'][0]==0:
                    assert row['both']==row['loose']
                    continue
                check(t['g'],z['items'],v,name=='both')
                stats[name]+=1
                stats['cuts']+=len(v['cuts'])
    assert not sys.stdin.read().strip() and next(data,None)is None
    print(json.dumps(stats,indent=2))
