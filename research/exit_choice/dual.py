"""Certificate-producing separation for a menu of physical exits."""
from functools import lru_cache

def minimum_cover(clauses):
    # Clause incidence of one exit. Merge equal incidences inside the
    # solver for this cut family only. Re-expand when adding a cut.
    cols={}
    adj={}
    for j,clause in enumerate(clauses):
        assert clause
        for e in clause:cols[e]=cols.get(e,0)|(1<<j)
    for e,r in sorted(cols.items()):adj.setdefault(r,e)
    by_clause=[[(m,e) for m,e in adj.items() if (m>>j)&1] for j in range(len(clauses))]
    order=sorted(range(len(clauses)),key=lambda j:len(by_clause[j]))
    @lru_cache(None)
    def visit(bits):
        if not bits:return ()
        row=next(j for j in order if bits>>j&1)
        return min(((e,)+visit(bits&~mask) for mask,e in by_clause[row]),key=lambda a:(len(a),a))
    return sorted(visit((1<<len(clauses))-1))

def prepare(F,B):
    # after the common first and second outcomes, any exit in R[ab,w] works
    return {a:{b:{v:frozenset(e for e,r in es.items() if r&v)
                  for q in B.values() for v in single(q)}
               for b,es in bs.items()} for a,bs in F.items()}

def single(mask):
    while mask:
        v=mask&-mask
        yield v;mask-=v

def separate(R,B,goal,keep):
    result=set();challenges={}
    for a,bs in R.items():
        possible=[]
        for q,mask in B.items():
            req=mask&goal
            if not req:continue
            clause=set();row={}
            for b,sets in bs.items():
                fail=[v for v in single(req) if not keep&sets[v]]
                if not fail:break
                w=min(fail,key=lambda v:(len(sets[v]),v))
                row[b]=w
                clause.update(sets[w])
            else:
                possible.append((q,clause,row))
        if not possible:return None
        q,clause,row=min(possible,key=lambda t:(len(t[1]),t[0]))
        result.update(clause)
        challenges[a]=[q,row]
    assert result and not result&keep
    return sorted(result),challenges

def certify(F,B,goals):
    R=prepare(F,B)
    cuts=[]
    while True:
        keep=minimum_cover([t[1] for t in cuts])
        candidates=[]
        for goal in goals:
            test=separate(R,B,goal,set(keep))
            if test is not None:candidates.append([goal,*test])
        if not candidates:return keep,cuts
        cuts.append(min(candidates,key=lambda c:(len(c[1]),c[0])))
