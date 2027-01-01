"""Independent DAG recursion for a controller with no private state."""
from collections import Counter
from itertools import combinations
from graph import maximal

def dag(prob,code):
    initial=code[()]
    edges={}
    leaves={}
    for p,s in code.items():
        if p in prob.d:
            assert leaves.setdefault(s,prob.d[p])==prob.d[p]
        else:
            out=tuple(sorted({code[q] for q in prob.nxt[p].values()}))
            assert edges.setdefault(s,out)==out
    assert edges.keys().isdisjoint(leaves.keys())
    return initial,edges,leaves

def check_upper(prob,code,claimed):
    # Compile once per vertex with more than one direct predecessor.
    root,edges,leaves=dag(prob,code)
    degree=Counter(v for out in edges.values() for v in out)
    fixed={v:(m,) for v,m in leaves.items()}
    order=[]
    seen=set()
    def post(v):
        if v in leaves or v in seen: return
        seen.add(v)
        for u in edges[v]: post(u)
        if degree[v]>1: order.append(v)
    post(root)
    def options(v):
        if v in fixed: return fixed[v]
        cols=[options(u) for u in edges[v]]
        if len(cols)==1: return cols[0]
        return maximal(x|y for a,b in combinations(cols,2) for x in a for y in b)
    def visit(i):
        # Unassigned reconvergences may select their suffix independently
        # for each incoming edge. Stop once this upper bound is certified.
        upper=options(root)
        if all(any(m & u == m for u in claimed) for m in upper):
            return
        assert i<len(order), ('better feasible policy',upper,claimed)
        v=order[i]
        for m in options(v):
            fixed[v]=(m,)
            visit(i+1)
        del fixed[v]
    visit(0)
