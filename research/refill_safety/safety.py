"""Test local exchange of repeated visits to the same refill edge, separately by depth."""
import sys,lzma,json
from collections import Counter,defaultdict
sys.path[:0]=['../refill_stream']
from stream import Tree, jobs, source, mass, bits, union, maximal, observe, step

def costs(node,cap=8):
    if isinstance(node,int):return {node:1}
    return step((costs(v) for v in node.values()),cap)

def tables(t,h,x):
    # One table per action at the parent of a reset. No resets further down.
    if x is not None:
        return {a:costs(v) for a,v in t.raw[h][x].items()}
    def visit(node):
        if None in node:
            p=node[None]
            return observe(costs(v) for v in t.raw[p].values())
        return step((visit(v) for v in node.values()),8)
    n=t.head
    for a in h:n=n[a]
    return {a:visit(v) for a,v in n.items()}

def exchanges(tab,active):
    # Process safe siblings first. A proof replaces >=2 arrivals by <=2,
    # one of which can still be this edge. Every other edge used is certified.
    unsafe=set(active)
    single={a:tuple(m for m,n in c.items()if n==1)for a,c in tab.items()}
    full={a:union(tab[a]) for a in active}
    tiers=[]
    while True:
        safe=maximal(m for a in tab.keys()-unsafe for m in single[a])
        good=set()
        for a in unsafe:
            if len(tiers)==0:
                if full[a] in single[a]:good.add(a)
                continue
            if any((r|s)&full[a]==full[a] for r in safe for s in (*safe,*single[a])):
                good.add(a)
        if not good and tiers:break
        unsafe-=good
        tiers.append(good)
        if not unsafe:break
    return tiers,unsafe

def pair_block(tab,rest):
    # Handle two (possibly mutually dependent) edges as one block.
    if len(rest)!=2:return False
    a,b=sorted(rest)
    return any((m|n)==(union(tab[a])|union(tab[b]))
               for m,i in tab[a].items() if i==1 for n,j in tab[b].items() if j==1)


def local(t,h,x,active,st):
    tab=tables(t,h,x)
    levels,rest=exchanges(tab,active)
    st['parents']+=1
    st['edges']+=len(active)
    for i,level in enumerate(levels):st['round'+str(i)]+=len(level)
    if len(levels)==1 and not rest:return 0
    st['contested']+=1
    if pair_block(tab,rest):
        st['paired']+=len(rest)
        rest=set()
    st['unresolved']+=len(rest)
    # Paired local antichains for all input label counts, no exchange shortcuts.
    before=step(tab.values(),1<<len(h))
    after=step(({m:n for m,n in c.items()if a not in active or n==1} for a,c in tab.items()),1<<len(h))
    if before!=after:
        assert rest
        st['local_gap']+=1
        bad=min(n for m,n in before.items() if not any(k<=n and m&y==m for y,k in after.items()))
        st['first'+str(bad)]+=1
        return 2
    return 1

def audit(key,d,stats,log,depths):
    t=Tree(d)
    for dep in depths:
        st=stats[dep]
        reset={p for p in t.reset if len(p)==dep+1}
        loc=defaultdict(set)
        for p in reset:
            if dep==3:
                for x,b in t.raw[p[:-1]].items():
                    if p[-1] in b:loc[p[:-1],x].add(p[-1])
            else:loc[p[:-1],None].add(p[-1])
        st['tasks']+=1
        if not loc:continue
        st['live']+=1
        flag=0
        for (h,x),active in sorted(loc.items()):
            code=local(t,h,x,active,st)
            flag=max(code,flag)
            if code==2:print(json.dumps(['local',key,dep,h,x]),file=log)
        if flag:
            st['checked']+=1
            clone=Tree(d)
            clone.reset=reset
            a=t.solve(8,'flow')
            b=clone.solve(8,'reload')
            if a!=b:
                assert flag==2
                st['root_gap']+=1
                st['uniform_gap']+=a[0].bit_count()>b[0].bit_count()
                print(json.dumps(['root',key,dep,len(a),len(b),a[0].bit_count(),b[0].bit_count()]),file=log,flush=True)

def batch(name):
    if name=='routes':
        live={(a,k) for a,k,left,(b,w,h),_ in map(json.loads,lzma.open('../one_pause/evidence/states.xz','rt'))if len(h)==3 and w[0]!='-'}
        assert len(live)==123
        return (r for r in source(name)if tuple(r[:2])in live)
    return source(name)

def sweep(name,rows,depths=(2,3)):
    stats=defaultdict(Counter)
    with open('target/'+name+'-gaps','w') as log:
        for key,d in jobs(rows):audit(key,d,stats,log,depths)
    for dep in depths:
        st=stats[dep]
        assert st['edges']==st['unresolved']+st['paired']+sum(n for k,n in st.items()if k.startswith('round'))
        print(name,dep,dict(sorted(st.items())),flush=True)
if __name__=='__main__':
    for name in sys.argv[1:]:sweep(name,batch(name),[int(k)for k in '123'])
