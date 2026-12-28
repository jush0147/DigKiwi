"""Exact message counts when one or both coordinates of a new pair are compressed."""
from analyze import each,routes,Counter
from functools import cache
from itertools import combinations

def encoding(r,pos):
    # Exact other coordinate j. A class of values for coordinate pos can share
    # a message iff for each j some old route handles every valid value in that class.
    full=1023
    valid=set().union(*r.values())
    feasible={full}
    adaptive=1
    for j in sorted({s[1-pos] for s in valid}):
        def mask(z):
            return sum(1<<int(s[pos]) for s in z if s[1-pos]==j)
        masks={mask(z)|(full^mask(valid)) for z in r.values()}
        masks={v for v in masks if not any((v|w)==w and v!=w for w in masks)}
        adaptive=max(adaptive,partition(tuple(masks))[0])
        z={v&w for v in feasible for w in masks}
        feasible={v for v in z if not any((v|w)==w and v!=w for w in z)}
    n,blocks=partition(tuple(sorted(feasible)))
    def code(v):return ''.join(str(i) for i in range(10) if v>>i&1)
    return adaptive,n,'/'.join(map(code,blocks))

def partition(masks):
    @cache
    def solve(left):
        if left==0:return 0,()
        return min((k+1,(m&left,)+blocks) for m in masks if m&(left&-left)
                   for k,blocks in [solve(left&~m)])
    return solve(1023)

def split(r):
    # Check a structural obstruction for all old routes with nonempty extensions.
    big=set()
    endpoints=set()
    for path,z in r.items():
        if not z:continue
        v=path[-1][1]
        endpoints.add(v)
        if v.bit_count()==1:
            forbidden=v
        else:
            assert v.bit_count()==11 and v<1<<20 and (v&1023).bit_count()>=7
            forbidden=v&(v>>10)
            big.update(s[0] for s in z)
        assert forbidden and all(not(forbidden>>int(x)&1) for s in z for x in s)
    assert len(big)<=4
    sing={v for v in endpoints if v.bit_count()==1}
    union=set().union(*(z for path,z in r.items() if path[-1][1] in sing))
    return len(big),len(sing),len(union)

def main():
    counts=Counter()
    with open('target/messages','w') as out:
        for b,a,w,_ in each():
            r=routes(b,a,w)
            x=encoding(r,0)
            y=encoding(r,1)
            dense,singles,light=split(r)
            if light==81:
                restricted={p:z for p,z in r.items() if p[-1][1].bit_count()==1}
                counts['y-single-vs-all',encoding(restricted,1)[1],y[1]]+=1
            if (b,a,w)==(7679,'947','LSTJIOZ'):
                for k in (3,4):
                    covers=[s for s in combinations(r,k) if len(set().union(*(r[p] for p in s)))==81]
                    binary=sum(encoding({p:r[p] for p in s},1)[1]==2 for s in covers)
                    print('example',k,'route covers',len(covers),'binary y',binary)
            counts['dense',dense]+=1
            counts['single',singles,light]+=1
            counts['x',*x[:2]]+=1
            counts['y',*y[:2]]+=1
            print(b,a,w,*x,*y,dense,singles,light,file=out)
    for k,v in sorted(counts.items()):print(*k,v)
if __name__=='__main__':main()
