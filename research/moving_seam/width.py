"""Minimize the number of distinct physical exit labels of an optimal policy."""
from functools import lru_cache
from game import union, bits


def representatives(pattern, states, depths):
    # Each bit denotes an (information-completion state, successful world) obligation.
    groups={}
    for e,m in pattern.items():
        if states[e][1] in depths:
            groups.setdefault(m,e)
    kept={}
    for m in sorted(groups,key=lambda v:(-v.bit_count(),v)):
        if not any(m & z == m for z in kept):
            kept[m]=groups[m]
    return list(kept.values())


class Circuit:
    """Term IDs 0 and 1 are the constants. All other nodes use positive variables."""
    def __init__(self, variables):
        self.nodes=[('0',()),('1',())]
        self.labels=variables
        self.names={}
        for i,e in enumerate(variables):
            self.names[e]=len(self.nodes)
            self.nodes.append(('v',(i,)))
        # Local caches: roots are independent.
        for f in ['replace','cost','require','scope','eval_once']:
            setattr(self,f,lru_cache(None)(getattr(self,f)))
        self.tab={}

    def close(self):
        for f in ['replace','cost','require','scope','eval_once']:
            getattr(self,f).cache_clear()
            delattr(self,f)

    def make(self,op,terms):
        absorb=int(op=='|')
        aa=set()
        for i in terms:
            if i==absorb:return absorb
            if i==1-absorb:continue
            kind,xs=self.nodes[i]
            if kind==op:aa.update(xs)
            else:aa.add(i)
        if not aa:return 1-absorb
        if len(aa)==1:return next(iter(aa))
        # In a conjunction discard any disjunction subsumed by a smaller
        # disjunction. Dual identity in a disjunction.
        terms=[]
        for i in aa:
            kind,xs=self.nodes[i]
            terms.append((i,frozenset([i] if kind=='v' else xs)))
        kept=[]
        for i,xs in sorted(terms,key=lambda t:(len(t[1]),t[0])):
            if not any(k<=xs for _,k in kept):
                kept.append((i,xs))
        if len(kept)==1:return kept[0][0]
        key=(op,tuple(sorted(i for i,_ in kept)))
        if key not in self.tab:
            self.tab[key]=len(self.nodes)
            self.nodes.append(key)
        return self.tab[key]

    def replace(self,k,j):
        op,xs=self.nodes[k]
        if op=='v':return 1 if j==xs[0] else k
        if k<2 or not (self.scope(k)>>j&1):return k
        return self.make(op,(self.replace(c,j) for c in xs))

    def scope(self,k):
        op,xs=self.nodes[k]
        if op=='v':return 1<<xs[0]
        return union(self.scope(c) for c in xs)

    def require(self,k):
        # A set hit by every satisfying assignment of k, not necessarily minimum.
        op,xs=self.nodes[k]
        if op=='v':return 1<<xs[0]
        if op=='&':return min(map(self.require,xs),key=lambda m:m.bit_count())
        return union(self.require(c)for c in xs)

    def eval_once(self,k,mask):
        op,xs=self.nodes[k]
        if k<2:return bool(k)
        if op=='v':return bool(mask>>xs[0]&1)
        return (all if op=='&' else any)(self.eval_once(c,mask)for c in xs)

    def cost(self,k):
        if k==1:return 0
        assert k
        op,xs=self.nodes[k]
        if op=='v':return 1<<xs[0]
        if op=='|':
            return min(map(self.cost,xs),key=lambda v:v.bit_count())
        # Independent conjuncts have additive costs.
        parts=[]
        for a in xs:
            s=self.scope(a)
            component=[a]
            rest=[]
            for t,group in parts:
                if s&t:
                    s|=t
                    component.extend(group)
                else:rest.append((t,group))
            parts=rest+[(s,component)]
        if len(parts)>1:
            return union(self.cost(self.make('&',group)) for _,group in parts)
        test=self.require(k)
        def option(bit):
            return bit | self.cost(self.replace(k,bit.bit_length()-1))
        return min(map(option,bits(test)),key=lambda v:v.bit_count())

    def solve(self,top):
        pick=self.cost(top)
        assert self.eval_once(top,pick)
        return sorted(self.labels[b.bit_length()-1] for b in bits(pick))


def build(g,atoms,pattern,depths):
    keep=representatives(pattern,g.states,depths)
    c=Circuit(keep)
    ids={a:c.make('|',(c.names[e] for e in keep if pattern[e]>>i&1))
         for i,a in enumerate(atoms)}
    for node,actions in g.rule.items():
        ids[node]=c.make('|',(c.make('&',(ids[t]for t in needs))
                              for needs in actions.values()))
    return c,ids[0,g.all]


def optimize(g,atoms,pattern,depths):
    c,k=build(g,atoms,pattern,depths)
    m=len(c.nodes)
    chosen=c.solve(k)
    metrics=[len(c.labels),m,len(c.nodes),c.cost.cache_info().currsize]
    c.close()
    return [chosen,metrics]


def cuts(g):
    a=g.g
    return [(a-2,), (a-1,), (a,), (a-1,a), (a-2,a-1,a)]
