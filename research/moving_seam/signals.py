"""Fixed encoding of x from early refill until d=g-2, common to all branches at a root."""
from functools import lru_cache
from itertools import combinations
from collections import Counter
from roots_mid import read,dump
from game import Game,bits


def partitions(mask,k):
    if k==1:
        yield (mask,)
        return
    smallest=mask&-mask
    others=list(bits(mask-smallest))
    for n in range(len(others)-k+2):
        for mates in combinations(others,n):
            b=smallest+sum(mates)
            for rest in partitions(mask-b,k-1):
                yield (b,)+rest


def tester(g):
    goal=sum(1<<h for h in g.valid)

    def groups(i,word):
        n=g.states[i][0]
        return [z for z in g.group[min(n+1,2)] if z&word]

    @lru_cache(None)
    def response(i,word,cell):
        # After early Z, one common action must be strictly optimal for each
        # x with positive continuation. Later previews can split the response.
        n,d,_,_,G=g.states[i]
        if d>=g.g-2:return True
        assert d+G>g.g
        blocks=[word<<((v.bit_length()-1)*g.n) for v in bits(cell)]
        if not any(b&g.F[i] for b in blocks):return True
        for j,m,_ in g.edges[i]:
            assert m==g.all
            if all((b&g.F[j]).bit_count()==(b&g.F[i]).bit_count() for b in blocks):
                if all(response(j,w,cell) for w in groups(i,word)):return True
        return False

    def possible(code):
        @lru_cache(None)
        def before(i,word):
            n,d,_,_,G=g.states[i]
            if d>=g.g-2:return True
            if d+G>g.g:
                return all(response(i,word,cell) for cell in code)
            b=word*g.stride
            if not g.F[i]&b:return True
            return any(all(before(j,w) for w in groups(i,word)) for j in g.opt[i,b])
        result=before(0,(1<<g.n)-1)
        before.cache_clear()
        return result

    return goal,possible,response.cache_clear


def analyze(g):
    goal,possible,clear=tester(g)
    counts=[]
    for k in range(1,10):
        good=[]
        tested=0
        for code in partitions(goal,k):
            tested+=1
            if possible(code):good.append(code)
        counts.append(tested)
        if good:
            clear()
            return [counts,good]


if __name__=='__main__':
    C=Counter()
    with open('target/signals','w') as out:
        for i,(x,t,r) in enumerate(zip(read('input'),read('input.graph'),read('analysis'),strict=True)):
            if not r:
                dump(out,None)
                continue
            g=Game(x,t)
            g.score()
            a=analyze(g)
            dump(out,a)
            k=len(a[0])
            assert (k==1)==(r[0][0]==r[0][1][1])
            C[(g.g,k)]+=1
            if k>1:print(i,g.g,k,len(a[1]),a[1][:2],flush=True)
    print(sorted(C.items()))
