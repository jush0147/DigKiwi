"""Exact information blocks and tie-preserving policy circuit up to the last old hole."""
from functools import reduce
from operator import or_


def union(xs):
    return reduce(or_, xs, 0)


def bits(m):
    while m:
        b=m & -m
        yield b
        m-=b


class Game:
    def __init__(self, x, graph):
        self.x=x
        self.g=g=x['g']
        self.n=n=len(x['words'])
        self.valid=[h for h in range(10) if h!=int(x['holes'][-1])]
        self.X=[((1<<n)-1)<<(h*n) for h in self.valid]
        self.all=union(self.X)
        self.stride=sum(1<<(h*n) for h in self.valid)
        self.rows=graph[2]
        self.states=[z[0] for z in self.rows]
        self.edges=[[(j,m*self.stride,k) for j,m,k in es] for _,es,_ in self.rows]
        self.U=[0]*len(self.rows)
        self.guard={}
        for i in reversed(range(len(self.rows))):
            state,edges,tail=self.rows[i]
            if tail:
                self.U[i]=union(m<<(col*n) for col,choices in tail for m,_ in choices)
                assert state[1]==g
            else:
                self.U[i]=union(m & self.U[j] for j,m,_ in self.edges[i])
                assert self.U[i] and all(j>i for j,_,_ in edges)
        assert (self.U[0] if self.U else 0)==sum(m<<(h*n) for h,m in enumerate(graph[0]))
        self.group=[]
        for length in range(3):
            T={}
            for t,w in enumerate(x['words']):
                T[w[:length]]=T.get(w[:length],0) | (1<<t)
            self.group.append(list(T.values()))

    def info(self,i,mode='strict'):
        n,d,_,_,G=self.states[i]
        visible=d+G>self.g
        if mode=='initial': visible=True
        if mode=='floor': visible=d>=self.g-2
        if mode=='after': visible=d>=self.g
        if mode=='first': visible=visible or n>=1
        k=min(n,2)
        if mode=='letters': k=2
        key=visible,k
        if key not in self.guard:
            if visible and len(self.group[k])==self.n:
                v=None
            elif visible:
                v=[m<<(h*self.n) for h in self.valid for m in self.group[k]]
            else:
                v=[m*self.stride for m in self.group[k]]
            self.guard[key]=v
        return self.guard[key]

    def fold(self,mode="strict",tie=False):
        # Each F[i] is a representative optimal success set, not an oracle union.
        # Ties may be different across the observation blocks of the same state.
        F=self.U.copy()
        if tie:self.opt={}
        for i in reversed(range(len(F))):
            info=self.info(i,mode)
            if info is None:
                continue
            assert self.states[i][1]<self.g
            candidates=[(j,m & F[j]) for j,m,_ in self.edges[i]]
            F[i]=0
            for b in info:
                if not self.U[i]&b or not candidates: continue
                val=max((m&b).bit_count() for j,m in candidates)
                if not val: continue
                opts=[(j,m&b) for j,m in candidates if (m&b).bit_count()==val]
                F[i]|=opts[0][1]
                if tie:self.opt[i,b]=[j for j,_ in opts]
        if tie:self.F=F
        return F[0].bit_count()

    def kind(self,i,j):
        if self.states[j][1]>self.states[i][1]:return 'D'
        mass=lambda k:sum(v.bit_count() for v in self.states[k][2])
        return 'Z' if mass(j)==mass(i)+4 else 'C'

    def score(self):
        a=self.fold(tie=True)
        alt=[self.fold(mode) for mode in ('after','floor','first','initial','letters')]
        assert alt[0]<=alt[1]<=a<=alt[2]<=alt[3]<=self.U[0].bit_count()
        assert a<=alt[4]<=self.U[0].bit_count()
        first={k:max((self.F[j].bit_count() for j,m,_ in self.edges[0]
                      if self.kind(0,j)==k),default=0) for k in 'DZC'}
        assert max(first.values())==a
        return [a,alt,self.U[0].bit_count(),first]

    def compile(self):
        # Fully known nodes need a path for each successful world. Record all
        # reachable dig-crossing states and the world masks for their suffixes.
        cache={}
        def reach(i):
            if i not in cache:
                choices={}
                d=self.states[i][1]
                for j,m,k in self.edges[i]:
                    if self.states[j][1]>d and d>=self.g-3:
                        choices[j]=choices.get(j,0) | (m & self.U[j])
                    for e,z in reach(j).items():
                        if m&z: choices[e]=choices.get(e,0)|(m&z)
                cache[i]=choices
            return cache[i]

        # Atom IDs are (entry, word bit); before completion no dig >= g-2.
        self.labels={}
        self.rule={}
        def visit(i,b):
            if (i,b) in self.rule:return
            assert self.states[i][1]<self.g-2
            actions={}
            for j in self.opt[i,b]:
                after=self.info(j)
                if after is None:
                    goal=b & self.U[j]
                    assert goal.bit_count()==(b&self.F[i]).bit_count()
                    needs=[(j,w) for w in bits(goal)]
                    if j not in self.labels:
                        z=dict(reach(j))
                        if self.states[j][1]==self.g-2:
                            z[j]=self.U[j]
                        self.labels[j]=z
                else:
                    needs=[(j,a&b) for a in after if a & b & self.F[j]]
                    for v in needs:
                        assert v in self.opt
                        visit(*v)
                actions[j]=needs
            self.rule[i,b]=actions
        visit(0,self.all)

    def atoms(self):
        return sorted({z for acts in self.rule.values() for sub in acts.values()
                       for z in sub if z not in self.rule})

    def pattern(self):
        atoms=self.atoms()
        by_exit={}
        for i,(j,w) in enumerate(atoms):
            for e,m in self.labels[j].items():
                if m&w:
                    by_exit[e]=by_exit.get(e,0)|(1<<i)
        return atoms,by_exit
