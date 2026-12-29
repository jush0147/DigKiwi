"""Packing of mutually incompatible missing cells with earlier dig credits."""
from certificates import forms,position,load,N,HERE,Path,Counter,sys,json
sys.path.insert(0,str(HERE.parent/'reserve'))
from lift import row_cost

def floors(a,h):
    y=0
    last=[0]*10
    used=set()
    mark={}
    def vacant(x,i):
        while a[i]>>x&1:i+=1
        return i
    first=[vacant(x,0)for x in range(10)]
    for col in h:
        y=vacant(col,max(y,last[col]))
        last[col]=y+1
        used.add(col)
        for x,i in enumerate(first):
            if i>=y or x in used or x in mark:continue
            if (x==0 or a[i]>>(x-1)&1) and (x==9 or a[i]>>(x+1)&1):
                mark[x]=vacant(x,i+1)
                last[x]=mark[x]+1
        yield y,sum(k>=y for k in mark.values())

def range_mask(x,u):
    a,b=sorted((x,u))
    return (2<<b)-(1<<a)

def conflict(a,i,x,j,u):
    # The immutable lower row comes first.
    d=abs(x-u)
    if i==j:return d>3 or bool(a[i]&range_mask(x,u))
    if d>2:return True
    if not d:return False
    # Adjacent after compaction. Can a path cross at a common free column?
    for v in range(min(x,u),max(x,u)+1):
        if not (a[i]&range_mask(x,v) or a[j]&range_mask(v,u)):return False
    # One intervening row and a one-column shift requires a free domino.
    if d==1 and any(not a[k]&range_mask(x,u) for k in range(i+1,j)):return False
    return True

templates=[set()for _ in range(10)]
for p in forms:
    for shape in forms[p].values():
        low=[x for v,x in shape if not v]
        if len(low)!=1:continue
        rows=[sum(1<<x for v,x in shape if v==y)for y in range(1,1+max(v for v,x in shape))]
        templates[low[0]].add(tuple(rows))

def access(a,x,z,y):
    # Put some slice of a dig at x into original row y. Lower slices
    # must fit some ordered subsequence of original rows starting at z.
    out=0
    for rows in templates[x]:
        pos=z
        for m in rows:
            if pos>y:break
            if not a[y]&m:out|=m
            while pos<y and a[pos]&m:pos+=1
            pos+=1
    return out

def packing(edges,supply,minimum):
    # Return only strict improvements on minimum. Bit i of edges[v] is
    # set for an earlier incompatible vertex. Future vertices can only
    # add possible suppliers, so their penalty cannot decrease.
    best=minimum
    witness=()
    def visit(mask,slots,picked):
        nonlocal best,witness
        while len(picked)+mask.bit_count()-slots.bit_count()>best and mask:
            i=mask.bit_length()-1
            mask^=1<<i
            extra=supply[i]|slots
            score=1+len(picked)-extra.bit_count()
            if score>best:
                best=score
                witness=picked+(i,)
            sub=mask&edges[i]
            if sub and score+sub.bit_count()>best:visit(sub,extra,picked+(i,))
    visit((1<<len(edges))-1,0,())
    return best,witness

def certificates(cap,h):
    a=cap+(0,)*(len(h)+12)
    vs=[];edges=[];sup=[];z=[]
    base=best=count=depth=0
    proof=None
    for j,(y,outside) in enumerate(floors(a,h)):
        z.append(y)
        prev=depth
        while depth<y:
            i=depth
            depth+=1
            missing=1023^a[i]
            count+=missing.bit_count()
            allowed=tuple((h[k],z[k]<i)for k in range(j)if z[k]<=i)
            base=max(base,row_cost(missing,allowed)[0])
            cols=[access(a,h[k],z[k],i)for k in range(j)]
            for x in range(10):
                if not (missing>>x&1):continue
                edges.append(sum(1<<k for k,(r,u)in enumerate(vs)if conflict(a,r,u,i,x)))
                sup.append(sum(1<<k for k,m in enumerate(cols)if m>>x&1))
                vs.append((i,x))
        base=max(base,(count+outside-3*j+3)//4)
        best=max(best,base)
        if prev<depth:
            best,w=packing(edges,sup,best)
            if w:
                proof=dict(deadline=j+1,cells=[vs[i]for i in w],slots=[sup[i]for i in w])
        yield base,best,proof

def holes(o):
    return tuple((1023^v).bit_length()-1 for v in reversed(o['rows'][:o['garbage_rows']]))

def audit_game(i,stats,examples):
    _,f,data,rows,games=load(i)
    g=games[0]
    remain=[o['remaining'] for o,k in g['trace']]+[0]
    for t,(o,_) in enumerate(g['trace']):
        n=t
        cap=position(o)
        h=holes(o)
        improved=False
        for j,(base,bound,proof)in enumerate(certificates(cap,h),1):
            while remain[n]>remain[t]-j:n+=1
            assert base<=bound<=n-t-j,(i,t,j,cap,h,proof)
            stats['prefixes']+=1
            stats['gain']+=bound-base
            stats['max_gain']=max(stats['max_gain'],bound-base)
            if bound>base:
                improved=True
                stats['improved']+=1
                multi=len(set(y for y,x in proof['cells']))>1
                stats['multi']+=int(multi)
                if multi and (not examples or bound-base>examples[-1]['gain']):
                    examples.append(dict(i=i,t=t,j=j,cap=cap,h=h[:j],base=base,bound=bound,
                                         gain=bound-base,actual=n-t-j,proof=proof))
        stats['snapshots']+=1
        stats['improved_snapshots']+=int(improved)
    if not f:return
    t=f['t']+f['pair']['D']+1
    for name,g in zip(['minus','plus'],games[2:4]):
        o=g['trace'][t][0]
        base,bound,_=list(certificates(position(o),holes(o)[:2]))[-1]
        stats[name+'_base_excluded']+=int(base>1)
        stats[name+'_graph_excluded']+=int(bound>1)
        stats[name+'_labels_N']+=int(f['pair']['neg' if name=='minus'else 'pos']['labels'].count('N')==len(f['pair']['W']))
        if bound>1:assert 'Y'not in f['pair']['neg' if name=='minus'else 'pos']['labels']

if __name__=='__main__':
    stats=Counter()
    examples=[]
    for i in range(N):
        before=stats['improved']
        audit_game(i,stats,examples)
        stats['starts_improved']+=int(stats['improved']>before)
    print(json.dumps(dict(stats=stats,examples=examples),indent=2))
