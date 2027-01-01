"""All inclusion-maximal supports, with a certificate for each."""
from collections import Counter
from graph import maximal,read,bits
from pack import Problem
from cuts import menus,double
from views import trie
from frontier import check_upper
import json
import sys

def unrestricted(d):
    return double(menus(trie(d)),False)

def frontier(prob,cap,code):
    cache={}
    out={}
    def visit(limits):
        key=frozenset(limits.items())
        if key in cache: return
        cache[key]=True
        opts=prob.optimize(cap,limits)
        conflicts=set()
        for support,(_,mask) in opts.items():
            if any(support&x==support for x in out):continue
            clash=None if code is None else prob.conflict(mask,code,cap)
            if clash:
                conflicts.add(frozenset(clash.items()))
            else:
                out[support]=mask
        if not conflicts or all(any(m&x==m for x in out) for m in opts): return
        # Each feasible controller satisfies one of the strict reductions,
        # independent of the currently considered success set.
        choice=min(conflicts,key=lambda r:(len(r),sorted(r)))
        for p,n in sorted(choice):
            visit({**limits,p:n-1})
            if all(any(m&x==m for x in out) for m in opts): return
    visit({})
    return {m:out[m] for m in maximal(out)}

def digest(col):
    return max(x.bit_count() for x in col)

def simple(prob,code):
    # Unfold a simple DAG by retaining one physical action per successor ID.
    chosen={}
    for p in prob.nxt:
        used=set()
        for q in prob.nxt[p].values():
            if code[q] not in used:
                chosen[q]=True
                used.add(code[q])
    return {leaf:m for leaf,m in prob.d.items()
            if all(leaf[:i] in chosen for i in range(1,len(leaf)+1))}

def all_supports(prob,cap,code):
    if code is None: return frontier(prob,cap,None)
    reduced=simple(prob,code)
    if len(reduced)==len(prob.d):
        return frontier(prob,cap,code)
    root=Problem(reduced,prob.start,prob.g)
    actual={p:code[p] for p in root.ids}
    decision=frontier(root,cap,actual)
    prob.calls+=root.calls
    return {m:sum(1<<prob.number[root.leaves[i]] for i in bits(mask)) for m,mask in decision.items()}

def chain(prob,cap):
    # The finer representation can always implement a coarser controller.
    # Recompute rather than duplicate certificates when a leaf witness uses
    # the same represented state under several action histories.
    cache={}
    result=[]
    for code in [None]+prob.codes:
        if code is None or any(prob.conflict(mask,code,cap) for mask in cache.values()):
            cache=all_supports(prob,cap,code)
        if code is not None and cap==1:
            check_upper(prob,code,cache)
        result.append(cache)
    return result

def run(table):
    counts=Counter()
    examples={}
    peak=0
    with open('target/'+table,'w') as f:
        for row,d,start in read(table):
            prob=Problem(d,start,row[4])
            one=chain(prob,1)
            opt=unrestricted(d)
            assert digest(opt)==row[8] and digest(one[0])==row[9]
            # A one-state certificate also fits any larger budget.
            if tuple(one[-1])==opt: two=[one[-1]]*5
            else: two=chain(prob,2)
            for cap,fs in enumerate((one,two),1):
                prev=opt
                for i,x in enumerate(fs):
                    assert all(any(m&v==m for v in prev)for m in x)
                    if tuple(x)!=tuple(prev):
                        counts['sets',cap,i]+=1
                        examples.setdefault((cap,i),(row[:4],len(prev),len(x),digest(prev),digest(x)))
                    if digest(prev)>digest(x): counts['score',cap,i]+=1
                    prev=x
            peak=max(peak,prob.calls)
            counts['jobs']+=1
            counts['calls']+=prob.calls
            def emit(family):
                return [[hex(m),hex(v)]for m,v in family.items()]
            print(json.dumps([row[:5],list(map(hex,opt)),list(map(emit,one)),list(map(emit,two))],
                             separators=(',',':')),file=f)
            if counts['jobs']%1000==0:print(counts['jobs'],peak,flush=True)
    print('peak',peak)
    for i,x in sorted(counts.items(),key=str):print(i,x)
    for i,x in examples.items():print('example',i,x)
if __name__=='__main__':
    run(sys.argv[1])
