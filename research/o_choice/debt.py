"""Retrospective lower bounds across *all* solutions of the local target."""
from functools import cache
from report import roots,out,Path,sys,json,csv,statistics
from witness import placements,holes,TYPES,landings
from physical import shapes as pose
from surface import shapes


def endpoints(o,p):
    h=holes(o)
    q=o['current']+''.join(o['next'])+p
    answers=set()
    stack=[]
    g=o['garbage_rows']
    a=o['rows'][g:]
    while a and not a[-1]:a.pop()
    def expand(a,g,t,r,d):
        if d==6:
            for rows,n,use,action in stack:
                p,rot,x,y=action
                cells=tuple((n+y+i,j) for i,m in enumerate(pose[p,rot,x]) for j in range(10) if m>>j&1)
                # Unit falls enlarge the set of allowed approaches.
                if cells not in landings(rows,n,use,True):return
            answers.add((t,a,r))
            return
        cur=q[t]
        rows=tuple(1023^(1<<k) for k in reversed(h[d:d+g]))+a+(0,)*(20-g-len(a))
        for v,u in sorted({(cur,r),(r,cur)}):
            for dig in range(int(t!=d),2):
                for b,action in placements(a,h[d],v,dig):
                    cleared=sum(m.bit_count() for m in b)<sum(m.bit_count() for m in a)+4-dig
                    G=min(o['remaining']-d-dig,max(3,g-1) if dig else g if cleared else 9)
                    assert G+len(b)<=20
                    stack.append((rows,g,v,action))
                    expand(b,G,t+1,u,d+dig)
                    stack.pop()
    expand(tuple(a),g,0,o['hold'],0)
    return sorted(answers)


@cache
def strip(a,h):
    m=n=0
    for v in a:
        if not(v>>h&1):break
        m|=1023^v
        n+=1
    answer=0
    while m:
        start=m&-m
        end=(m+start)&~m
        run=end-start
        answer+=(sum((run&~v).bit_count() for v in a[:n])+3)//4
        m^=run
    return answer

@cache
def hit(a,h,p):
    return any(m[0]==1<<h and all(not (b&c)for b,c in zip(a,m[1:]))for m,_ in shapes[p])


@cache
def options(a,p):
    # Forget upper rows, and forget all new material above the tracked rows.
    # Preserve the identity and compaction of every row we do keep.
    after={a}
    for m,_ in shapes[p]:
        for y in range(len(a)):
            parts=list(zip(a[y:],m))
            if any(b&v for b,v in parts):continue
            b=a[:y]+tuple(r|v for r,v in parts if r|v!=1023)+a[y+len(m):]
            after.add(b)
    return sorted(after,key=lambda b:(len(b),sum(10-v.bit_count() for v in b)))

@cache
def feasible(a,h,q,r):
    if strip(a,h)>=len(q):return False
    if len(a)>1 and not feasible(a[:-1],h,q,r):return False
    for v,u in ((r,q[0]),(q[0],r)):
        if hit(a,h,v):return True
        if len(q)==1:continue
        for b in options(a,v):
            if feasible(b,h,q[1:],u):return True
    return False

def earliest(a,h,q,r):
    # For a relaxation of k rows, a negative result proves a physical loss.
    for j in range(1,7):
        if all(feasible(a[:k],h,q[:j],r) for k in range(1,min(3,len(a))+1)):
            return j
    return 7

def run(dest):
    tapes=json.load(open(out/'draw.json'))['tapes']
    transfer={(int(v['game']),int(v['world']),v['arm']):v for v in csv.DictReader(open(dest/'transfer.csv'))}
    rows=[]
    detail=[]
    for i,root in enumerate(roots):
        tables={p:endpoints(root['o'],p) for p in root['pool']}
        detail.append(dict(game=root['game'],endpoints=tables))
        for p,states in tables.items():
            assert bool(states)==bool(root['F']&(1<<TYPES.index(p)))
        for j,test in enumerate(tapes[i]):
            q,h=test['q'],test['h'][6]
            states=tables[q[6]]
            g=root['game']
            if not states:
                assert transfer[g,j,'C']['covered']=='0'
                continue
            vals=[(t+earliest(a,h,q[t:t+6],r),t+1+strip(a,h)) for t,a,r in states]
            low=min(n for n,_ in vals)
            # Both are necessary. The strip bound can exceed the search horizon.
            strong=min(max(n,s) for n,s in vals)
            base=min(s for _,s in vals)
            c=transfer[g,j,'C']
            assert c['covered']=='1'
            for arm in 'WFC':
                actual=transfer[g,j,arm]
                if int(actual['d6'])<=7:assert strong<=int(actual['d7'])
            rows.append(dict(game=g,world=j,covered=c['covered'],letter=q[6],hole=h,caps=len(states),
                             strip=base,projected=low,bound=strong,W=int(transfer[g,j,'W']['d7']),C=int(c['d7'])))
    assert len(rows)==192
    (dest/'endpoints.json').write_text(json.dumps(detail,indent=2)+'\n')
    with open(dest/'debt.csv','w')as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    def desc(a):
        return dict(n=len(a),strip=statistics.mean(r['strip']for r in a),bound=statistics.mean(r['bound'] for r in a),
                    W=statistics.mean(r['W'] for r in a),C=statistics.mean(r['C'] for r in a),
                    slower=sum(r['bound']>r['W'] for r in a),tied=sum(r['bound']==r['W'] for r in a))
    print(json.dumps(dict(total=desc(rows),roots={root['game']:desc([r for r in rows if r['game']==root['game']])for root in roots}),indent=2))

if __name__=='__main__':run(Path(sys.argv[1]))
