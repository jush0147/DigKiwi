"""Test a closed-form condition for R298 and all rank-two coarsenings on R248/R298."""
from itertools import chain
from collections import Counter
from game import Game
from roots_mid import read
from signals import partitions,tester
from pairs import numeric


def formula(code):
    def cell(h):
        return next(m for m in code if m>>h&1)
    a=cell(4) & 0x19f
    b=cell(9) & 0x38f
    return a&~0x16==0 or b&~0x202==0 or b&~0x300==0


if __name__=='__main__':
    for i,(x,t) in enumerate(zip(read('input'),read('input.graph'),strict=True)):
        if i not in (248,298):continue
        g=Game(x,t)
        g.score()
        goal,ok,clear=tester(g)
        if i==298:
            print('tied first moves',g.opt[0,g.all])
            for j in [0,7,9,21,18]:
                for v,_,cmd in g.edges[j]:
                    if j==0 and v not in (7,9):continue
                    print(j,v,cmd,g.kind(j,v),[h for h in g.valid if g.U[v]>>h&1])
            C=Counter()
            codes=list(chain.from_iterable(partitions(goal,k) for k in range(1,10)))
            for b in range(0,len(codes),300):
                chunk=codes[b:b+300]
                for code,score in zip(chunk,numeric(g,chunk),strict=True):
                    assert formula(code)==ok(code)==(score==7)
                    C[score]+=1
            print('R298 all set partitions',sum(C.values()),sorted(C.items()))
        trial=list(partitions(goal,7))
        N=numeric(g,trial)
        for code,score in zip(trial,N,strict=True):
            assert ok(code)==(score==g.F[0].bit_count())
            if not ok(code):
                print('loss',i,[tuple(h for h in g.valid if m>>h&1)
                                for m in code if m.bit_count()>1],score)
        clear()
