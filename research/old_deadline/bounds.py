"""Envelope given only the number of words per node and each survival-constrained optimum."""
from itertools import combinations_with_replacement,product
from functools import lru_cache

def lower(T,B,v):
    return max([0]+[b*((v-t+b-1)//b) for t,b in zip(T[1:],B,strict=True)])

def single(total,b,N,v):
    # Smallest j whose top j blocks are enough even if the total is spread as evenly as possible.
    d,r=divmod(total,N//b)
    if v<=r*(d+1):return b*((v+d)//(d+1))
    return b*(r+(v-r*(d+1)+d-1)//d)

def upper(T,B,v):
    if v<=T[-1]:return 0
    return min(single(t,b,B[0],v) for t,b in zip(T[:-1],B,strict=True) if t>=v)

# A mode consists of free joint successes and disjoint optional blocks.
# Taking a block loses that entire old-deadline block and gains its indicated successes.
def mode(joint,blocks,B):
    N=B[0]
    layer=[joint]* (len(B)+1)
    best={0:joint}
    taken=set()
    for d,start,gain in blocks:
        size=B[d-1]
        block=set(range(start,start+size))
        assert not taken&block and 0<=gain<=size and start%size==0 and start+size<=N
        taken|=block
        for i in range(d):layer[i]+=gain
        for k,w in list(best.items()):best[k+size]=max(w+gain,best.get(k+size,0))
    assert joint+len(taken)<=N
    return tuple(layer),best

def combine(modes,N):
    T=tuple(map(max,zip(*(m[0] for m in modes))))
    costs=[N+1]*(N+1)
    for _,options in modes:
        for c,v in options.items():costs[v]=min(costs[v],c)
    for i in range(N-1,-1,-1):costs[i]=min(costs[i],costs[i+1])
    return T,costs[:T[0]+1]

def validate(B):
    N=B[0]
    checked=0
    for rev in combinations_with_replacement(range(N+1),len(B)+1):
        T=rev[::-1]
        modes=[mode(T[-1],[],B)]
        for i,b in enumerate(B):
            d,r=divmod(T[i],N//b)
            modes.append(mode(0,[(i+1,j*b,d+int(j<r)) for j in range(N//b)],B))
        assert combine(modes,N)==(T,[upper(T,B,v) for v in range(T[0]+1)])
        for v in range(T[-1]+1,T[0]+1):
            L=lower(T,B,v)
            blocks=[]
            start=0
            for i,b in enumerate(B):
                while start+b<=L:
                    blocks.append((i+1,start,max(0,min(b,v-start))))
                    start+=b
            assert start==L
            modes.append(mode(max(0,v-L),blocks,B))
        assert combine(modes,N)==(T,[lower(T,B,v) for v in range(T[0]+1)])
        checked+=1
    print('attainable curves',B,checked)

def exhaustive(B):
    # Enumerate all joint counts and all antichains of first failures including every gain assignment.
    @lru_cache(None)
    def options(d):
        b=B[d]
        choices=set()
        for gain in range(b+1):
            choices.add((0,((d+1,0,gain),)))
        if d==len(B)-1:
            choices.update([(0,()),(1,())])
        else:
            for children in product(options(d+1),repeat=b//B[d+1]):
                cuts=tuple((k,u+i*B[d+1],v) for i,(_,blocks) in enumerate(children) for k,u,v in blocks)
                choices.add((sum(k for k,_ in children),cuts))
        return choices
    N=B[0]
    for j,cuts in options(0):
        T,cost=combine([mode(j,cuts,B)],N)
        assert all(lower(T,B,v)<=n<=upper(T,B,v) for v,n in enumerate(cost))
    print('all single modes',B,len(options(0)))
if __name__=='__main__':
    for profile in [[1],[2,1],[6,3,1],[6,6,1],[8,4,2,1],[12,4,2,1]]:
        validate(profile)
        if profile[0]<=8:exhaustive(profile)
