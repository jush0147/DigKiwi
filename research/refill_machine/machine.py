"""Compile leaf witnesses to a binary transducer. No tree-DP calls."""
from collections import Counter,defaultdict
import json
from graph import bits,union,read,maximal
from pack import Problem
from frontier import dag

NAMES=('path','board','flat','action','type')

def controller(prob,level,M,leaf_mask):
    """At a given state and slot, test membership in the first outgoing mask."""
    code=prob.codes[level-1] if level else {p:i for i,p in enumerate(prob.ids)}
    choice=defaultdict(list)
    used=set()
    for i in bits(leaf_mask):
        used.update(prob.parents[i])
    states=Counter()
    steps={}
    for p in sorted(used|{()},key=lambda p:(-len(p),p)):
        key=code[p]
        pairs=choice[p]
        assert bool(pairs)==(p in prob.nxt)
        if not pairs:
            assert p in prob.d
        for i in range(0,max(1,len(pairs)),2):
            slot=states[key]
            assert slot<(M if p else 1)
            states[key]+=1
            pair=pairs[i:i+2]
            m=union(edge[0] for edge in pair) if pair else prob.d[p]
            steps[key,slot]=(m,pair)
            if p:
                choice[p[:-1]].append((m,key,slot))
    return code,steps

def decode(prob,code,steps,xy):
    """Trace one successful world. Only the predicate inspects xy."""
    p=()
    slot=0
    while p in prob.nxt:
        _,opts=steps[code[p],slot]
        # Uncovered worlds are outside the promise. They also follow a branch.
        i=int(len(opts)==2 and not (opts[0][0]>>xy&1))
        _,dest,slot=opts[i]
        p=min(q for q in prob.nxt[p].values() if code[q]==dest)
    return p

def verify(prob,level,M,family):
    code=None
    for support,leaf_mask in family.items():
        code,steps=controller(prob,level,M,leaf_mask)
        assert steps[code[()],0][0]==support
        for xy in bits(support):
            assert prob.d[decode(prob,code,steps,xy)]>>xy&1

def unhex(raw):
    return {int(m,16):int(x,16) for m,x in raw}

def load(table):
    with open('target/'+table) as f:
        for (row,d,start),(key,opt,A,B) in zip(read(table),map(json.loads,f),strict=True):
            assert row[:5]==key
            yield row,Problem(d,start,row[4]),tuple(int(x,16) for x in opt),[[unhex(f) for f in seq] for seq in (A,B)]

def global_codes(p,db,plain):
    # State IDs of two shared acyclic dictionaries. Terminal masks are literal.
    ids=[{},{}]
    for path in sorted(p.ids,key=len,reverse=True):
        if path in p.d:
            exact=reduced=p.d[path]
        else:
            exact=tuple(sorted((a,ids[0][v]) for a,v in p.nxt[path].items()))
            reduced=tuple(sorted({ids[1][v] for v in p.nxt[path].values()}))
        ids[0][path]=db.setdefault(exact,len(db))
        ids[1][path]=plain.setdefault(reduced,len(plain))
    return ids[0][()],ids[1][()]

def count_edges(state):
    return sum(len(key) for key in state if isinstance(key,tuple))

def tally(table):
    total=Counter()
    labels=Counter()
    nodes=Counter()
    reg=Counter()
    whole={}
    plain={}
    roots=[set(),set()]
    prior={}
    changed=open('target/gaps-'+table,'w')
    for row,p,opt,(A,B) in load(table):
        key=row[:4]
        total['contexts']+=1
        total['paths']+=len(p.d)
        total['unlimited']+=len(opt)
        reg['opt']+=max(m.bit_count() for m in opt)
        local=[{pr:j for j,pr in enumerate(p.ids)}]+p.codes
        x,y=global_codes(p,whole,plain)
        roots[0].add(x)
        roots[1].add(y)
        for i,c in enumerate(local):
            root,edges,leaves=dag(p,c)
            nodes['all',i]+=len(edges)+len(leaves)
            nodes['internal',i]+=len(edges)
            nodes['edges',i]+=sum(map(len,edges.values()))
        for M,spec in enumerate((A,B),1):
            last=opt
            for j,fam in enumerate(spec):
                # Check the explicit certificate including state bounds.
                verify(p,j,M,fam)
                now=tuple(fam)
                assert maximal(now)==now and all(any(x&z==x for z in last)for x in now)
                best=max(x.bit_count()for x in now)
                old=max(x.bit_count()for x in last)
                reg[M,j]+=best
                labels[M,j,'masks']+=len(now)
                if now!=last:
                    labels[M,j,'set']+=1
                    if old>best:
                        labels[M,j,'score']+=1
                    print(*key,M,NAMES[j],old,best,*(hex(x) for x in last if not any(x&y==x for y in now)),file=changed)
                if now!=opt:
                    labels[M,j,'abs']+=1
                if best<max(x.bit_count() for x in opt):
                    labels[M,j,'loss']+=1
                last=now
        assert max(m.bit_count() for m in A[0])==row[9]
        if table=='routes':
            bundle=prior.setdefault(tuple(key[:3]),Counter())
            for i,fam in enumerate(A):
                bundle[i]+=max(m.bit_count() for m in fam)
            bundle[5]+=max(m.bit_count() for m in opt)
            bundle[6]+=row[5]
    changed.close()
    print(table,dict(total),'unlimited score',reg['opt'])
    print('state vertices internal edges')
    for i,name in enumerate(NAMES):
        print(name,*[nodes[k,i] for k in ('all','internal','edges')])
    for db,name,rs in zip((whole,plain),('action','type'),roots):
        print('global',name,len(db),sum(isinstance(k,tuple) for k in db),count_edges(db),'roots',len(rs))
    print('M state masks score incremental-set incremental-score cumulative-set cumulative-score')
    for m in (1,2):
        for j,name in enumerate(NAMES):
            print(m,name,labels[m,j,'masks'],reg[m,j],*[labels[m,j,n] for n in ('set','score','abs','loss')])
    if prior:
        best=defaultdict(Counter)
        for (a,k,z),bundle in prior.items():
            best[a,k]|=bundle
        print('sum after choosing z', [sum(v[j] for v in best.values()) for j in range(7)])
if __name__=='__main__':
    import sys
    tally(sys.argv[1])
