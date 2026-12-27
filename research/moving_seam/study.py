import sys
from roots_mid import read,dump
from game import Game
from width import optimize,cuts


def study(x,t):
    if not t[2]:return None
    g=Game(x,t)
    scores=g.score()
    g.compile()
    atoms,pattern=g.pattern()
    results=[optimize(g,atoms,pattern,c) for c in cuts(g)]
    a,b,c,d,e=[len(m[0]) for m in results]
    assert d<=min(b,c) and e<=min(a,d)
    return [scores,[len(g.rule),len(atoms),len(pattern)],results]


if __name__=='__main__':
    path=sys.argv[1] if len(sys.argv)>1 else 'input'
    for x,t in zip(read(path),read(path+'.graph'),strict=True):
        dump(sys.stdout,study(x,t))
        sys.stdout.flush()
