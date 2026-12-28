"""Exact branch and bound over the table family for encoding one coordinate."""
from model import *
def search(fam,k):
    full=(1<<len(fam))-1
    masks=list(fam)
    hit=[]
    n=union(masks).bit_length()
    for j in range(n):
        hit.append(sum(1<<i for i,v in enumerate(masks) if v>>j&1))
    order=sorted(range(n),key=lambda j:hit[j].bit_count())
    row=[hit[j] for j in order]
    cols=[sum(1<<b for b,j in enumerate(order) if mask>>j&1) for mask in masks]
    choices=[[i for i in bits(s)] for s in row]
    freq=Counter()
    def walk(m,t):
        freq[t]+=1
        if not m:return ()
        if t==1:
            allowed=full
            while m and allowed:
                b=m&-m;m^=b
                allowed&=row[b.bit_length()-1]
            return ((allowed&-allowed).bit_length()-1,) if allowed else None
        j=(m&-m).bit_length()-1
        z={m&~cols[i]:i for i in choices[j]}
        rest=[]
        for other in sorted(z,key=int.bit_count):
            if any(other&v==v for v in rest):continue
            rest.append(other)
            p=walk(other,t-1)
            if p is not None:return (z[other],)+p
        return None
    res=walk((1<<n)-1,k)
    return [fam[masks[i]] for i in res] if res is not None else None,sorted(freq.items())
def partitions(n,k):
    if k==n:
        yield tuple(1<<i for i in range(n))
    elif k==1:yield ((1<<n)-1,)
    else:
        for z in partitions(n-1,k-1):yield z+(1<<(n-1),)
        for z in partitions(n-1,k):
            for j in range(k):yield z[:j]+(z[j]|1<<(n-1),)+z[j+1:]
def catalogue(roots,k):
    best={}
    rows=list(roots.values())
    @cache
    def support(m):
        return sum(1<<j for j,f in enumerate(rows) if good(f,m))
    for table in partitions(10,k):
        ok=(1<<len(roots))-1
        for m in table:ok&=support(m)
        if ok:best.setdefault(ok,table)
    return best

def key(kind,i):
    h=cases[i][1]
    if kind=='free':return str(i)
    if kind=='count_tail':return str(len(h))+h[-2:]
    if kind=='count_head':return str(len(h))+h[:2]
    if kind=='first2':return h[:2]
    if kind=='ends':return h[0]+h[-1]
    return h[-int(kind):]

def solve(q,kind,cat,out):
    # Grouping must retain every root of the same public key.
    groups=defaultdict(list)
    for j,i in enumerate(Y):
        groups[key(kind,i)].append(j)
    req=[sum(1<<j for j in v) for v in groups.values()]
    if kind=='free':
        fam=cat
    else:
        fam={sum(1<<j for j,b in enumerate(req) if c&b==b):tab for c,tab in cat.items()}
    covered=union(fam)
    bad=[(k,[list(Y)[j] for j in g]) for b,(k,g) in enumerate(groups.items()) if not covered>>b&1]
    if bad:
        print(q,kind,len(groups),'impossible',bad,flush=True)
        return
    assert union(fam)==(1<<len(req))-1
    # Bounds from the unrestricted selector are established first.
    start=1 if kind=='free' else free[q]
    for t in range(start,20):
        tables,nodes=search(fam,t)
        if tables is not None:
            assert len(tables)==t
            if kind=='free':free[q]=t
            print(q,kind,len(groups),'min',t,'lower nodes',lower if t>start else 'inherited',flush=True)
            by_key={k:next(j for j,tab in enumerate(tables)
                      if all(accepts(Y[list(Y)[x]],tab) for x in g)) for k,g in groups.items()}
            print(json.dumps([q,kind,tables,by_key],separators=(',',':')),file=out,flush=True)
            return
        lower=nodes
    raise AssertionError('limit')

if __name__=='__main__':
    free={}
    assert not catalogue({464:Y[464]},6)
    print('R464 rejects all 22827 six-class partitions')
    with open('target/ytables','w') as out:
        for q in [10,9,8,7]:
            cat=catalogue(Y,q)
            assert len(cat)=={7:5880,8:750,9:45,10:1}[q]
            for kind in ('free','1','2','3','4','first2','ends'):
                solve(q,kind,cat,out)
            if q==8:
                for kind in ("count_tail","count_head"):solve(q,kind,cat,out)
