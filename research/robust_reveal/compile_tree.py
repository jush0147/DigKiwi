"""Build one reusable expression on a forward support list."""
from family import Family
from functools import reduce
FULL=tuple(1<<i for i in range(10))
DEFER=(1023,)

def build(g,items,limit=600000,dual=False):
    fields=('mask','early') if dual else ('mask',)
    worlds=sorted({(z['w'],z['R'],s,e)for z in items for s in range(10)
                   for e,field in enumerate(fields)if z[field]>>s&1})
    ids={w:i for i,w in enumerate(worlds)}
    F=Family(worlds,limit)
    tree={}
    for z in items:
        w,r=z['w'],z['R']
        a=tree
        d=0
        for j,m in enumerate(z['stem'],1):
            d+=int(m&31==0)
            obs=(w[:j],r if j>=z['jR']else -1)
            a=a.setdefault(m,{}).setdefault(obs,{})
            if d==g-1:
                assert j>=len(w)and j>=z['jS']
                for s in range(10):
                    for e,field in enumerate(fields):
                        if z[field]>>s&1:a[None]=a.get(None,0)|1<<ids[w,r,s,e]
                break
            if j==z['jS']:
                assert m&31 and j>=z['jR']
                a=a.setdefault('signal',{})
    # Use negative integers for a family to project and recombine at disclosure.
    # A positive constant is already compiled. Internal nodes are tuples.
    def gate(op,children):
        fixed=1
        terms=[]
        for c in children:
            if isinstance(c,int)and c>0:
                fixed=op(fixed,c)
            else:terms.append(c)
        if not terms:return fixed
        if fixed==1 and len(terms)==1:return terms[0]
        return op,fixed,tuple(terms)
    def visit(t):
        if None in t:return F.power(t[None])
        if 'signal' in t:
            assert len(t)==1
            v=visit(t['signal'])
            assert isinstance(v,int) and v>0
            return -v
        return gate(F.either,(gate(F.product,map(visit,branches.values()))for branches in t.values()))
    heads={m:visit({m:t})for m,t in tree.items()}
    def solve(part):
        def go(n):
            if isinstance(n,int):
                return n if n>0 else F.split(-n,part)
            op,fixed,terms=n
            return reduce(op,map(go,terms),fixed)
        return [go(n)for n in heads.values()]
    return F,list(heads),solve
