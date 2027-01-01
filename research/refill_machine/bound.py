"""A structural sufficient test and an independent check using only the book."""
from collections import Counter
from functools import cache
from itertools import combinations_with_replacement
import sys
from player import load_book


def maximal(values):
    out=[]
    for a in sorted(set(values),key=int.bit_count,reverse=True):
        if not any(a&~b==0 for b in out):
            out.append(a)
    return tuple(sorted(out))


def test(table):
    db=load_book('target/book-'+table+'.xz')
    graph={}
    for i,(v,terminal) in enumerate(zip(db['type'],db['output'],strict=True)):
        options=db['decoder'].get(str(i),{})
        assert (terminal is None)==bool(options)
        for w,(_,j) in options.items():
            assert db['type'][j]==int(w)
        sig=(terminal,tuple(sorted(int(w) for w in options)))
        assert graph.setdefault(v,sig)==sig
    assert len(graph)==len(set(graph.values()))

    @cache
    def family(v):
        t,kids=graph[v]
        if not kids:
            return (t,)
        choices=maximal(m for w in kids for m in family(w))
        return maximal(a|b for a,b in combinations_with_replacement(choices,2))

    def upper(root):
        # IDs are assigned in postorder. Longest route bounds the number of
        # prefix-free answer strings that can terminate at a given vertex.
        depth={}
        def visit(v,t):
            if depth.get(v,-1)>=t:return
            depth[v]=t
            for w in graph[v][1]:
                assert w<v
                visit(w,t+1)
        visit(root,0)
        bounds={}
        for v in sorted(depth):
            kids=graph[v][1]
            n=sum(bounds[w] for w in kids)
            bounds[v]=min(1<<depth[v],len(family(v)),(n+1)//2) if kids else 1
        return max(bounds.values())

    hist=Counter()
    checked=Counter()
    for label,variants in db['programs'].items():
        root=int(label)
        assert tuple(sorted(m for m,_ in variants))==family(root)
        ub=upper(root)
        hist[ub]+=1
        for target,policy in variants:
            live=set()
            def traverse(v,s):
                if (v,s) in live: raise AssertionError('duplicate visit')
                live.add((v,s))
                assert s in (0,1)
                t,kids=graph[v]
                if not kids: return t
                opts=policy[f'{v}:{s}']
                assert len(opts) in (1,2)
                total=0
                for m,w,a in opts:
                    assert w in kids and m==traverse(w,a)
                    total|=m
                return total
            assert target==traverse(root,0)
            assert len(policy)==sum(bool(graph[v][1]) for v,s in live)
            checked[1+max(s for v,s in live)]+=1
    print(table,'root upper bounds',sorted(hist.items()),'compiled occupancy',sorted(checked.items()))

if __name__=='__main__':
    for table in sys.argv[1:]:
        test(table)
