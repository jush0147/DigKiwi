"""Independent scalar Bellman recursion on the graph. Split only after the action."""
from functools import lru_cache
from roots_mid import read
from game import Game,bits


def solve(g,mode):
    # Public observation determined by events, not by an absolute G threshold.
    @lru_cache(None)
    def split(n,revealed,mask):
        groups={}
        for bit in bits(mask):
            col,i=divmod(bit.bit_length()-1,g.n)
            word=g.x['words'][i]
            obs=(col if revealed else -1, word if mode=='letters' else word[:n])
            groups[obs]=groups.get(obs,0)|bit
        return tuple(groups.values())

    def action(i,j,revealed,mask):
        n,d,*_=g.states[j]
        if mode=='floor':show=d>=g.g-2
        elif mode=='after':show=d>=g.g
        elif mode=='first':show=True
        else:show=revealed or d>=g.g-2 or g.kind(i,j)=='Z'
        return sum(best(j,show,b) for b in split(n,show,mask))

    @lru_cache(None)
    def best(i,show,b):
        if not (g.U[i]&b):return 0
        if b.bit_count()==1:return 1
        assert g.states[i][1]<g.g
        scores=[]
        for j,m,_ in g.edges[i]:
            if not b&m:continue
            assert b&m==b
            if b&g.U[j]:scores.append((action(i,j,show,b),j))
        v=max(scores)[0]
        if mode=='strict':
            assert {j for a,j in scores if a==v}==set(g.opt[i,b])
        return v

    show=mode=='initial'
    result=sum(best(0,show,b) for b in split(0,show,g.all))
    best.cache_clear()
    split.cache_clear()
    return result


if __name__=='__main__':
    total=0
    for x,t,r in zip(read('input'),read('input.graph'),read('analysis'),strict=True):
        if not r:continue
        g=Game(x,t)
        g.score()
        for mode,v in zip(('strict','after','floor','first','initial','letters'),
                           [r[0][0],*r[0][1]],strict=True):
            assert solve(g,mode)==v
            total+=1
    print('scalar checks',total)
