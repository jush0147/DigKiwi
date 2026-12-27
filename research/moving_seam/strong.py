"""Preserve every optimal prefix through information completion."""
from roots_mid import read,dump
from width import Circuit,representatives,cuts
from game import Game
import sys


def cover(g,atoms,p,levels):
    keep=representatives(p,g.states,levels)
    c=Circuit(keep)
    k=c.make('&',(c.make('|',(c.names[e] for e in keep if p[e]>>i&1))
                  for i in range(len(atoms))))
    pick=c.solve(k)
    c.close()
    return pick


def diagnostics(x,t):
    if not t[2]:return None
    g=Game(x,t)
    g.score()
    g.compile()
    atoms,p=g.pattern()
    picks=[cover(g,atoms,p,c) for c in cuts(g)]
    gaps=[]
    for depth in (g.g-1,g.g):
        past=representatives(p,g.states,(depth-1,))
        gaps.append(sorted(j for j in p if g.states[j][1]==depth
                           and not any(p[j]&p[e]==p[j] for e in past)))
    actions=[]
    for mode in ('strict','floor','after'):
        g.fold(mode,tie=True)
        actions.append({k:max((g.F[j].bit_count() for j,m,_ in g.edges[0]
                             if g.kind(0,j)==k),default=0) for k in 'DZC'})
    return [picks,gaps,actions]


if __name__=='__main__':
    path=sys.argv[1] if len(sys.argv)>1 else 'input'
    for x,t in zip(read(path),read(path+'.graph'),strict=True):
        dump(sys.stdout,diagnostics(x,t))
        sys.stdout.flush()
