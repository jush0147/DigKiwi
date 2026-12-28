"""Enumerate inclusion-minimal infeasible cells via private witnesses."""
from model import *
from math import prod

def blockers(f):
    # Collapse words with identical sets of supporting strategies.
    grouped=defaultdict(list)
    for k in bits(ALL):
        a=sum(1<<j for j,v in enumerate(f) if v>>k&1)
        if a+1!=1<<len(f):grouped[a].append(k)
    sig=list(grouped)
    # Need a selected word outside each attainable support set.
    excluded=[sum(1<<i for i,s in enumerate(sig) if not(s>>j&1)) for j in range(len(f))]
    # covered words = complement of sig inside e.
    def visit(chosen,allowed,unhit,private):
        if not unhit:
            yield tuple(grouped[sig[j]] for j in chosen)
            return
        branch=min((excluded[j]&allowed for j in bits(unhit)),key=int.bit_count)
        for i in bits(branch):
            allowed^=1<<i
            # Every selected point needs a private edge not hit by any other.
            if all(v&sig[i] for v in private):
                yield from visit(chosen+(i,),allowed,unhit&sig[i],
                                 tuple(v&sig[i] for v in private)+(unhit&~sig[i],))
    yield from visit((),(1<<len(sig))-1,(1<<len(f))-1,())

def main():
    counts=Counter()
    sizes=Counter()
    largest={}
    with open('target/blockers','w') as out:
        for i,f in F.items():
            c=Counter()
            for fam in blockers(f):
                z=union(1<<a[0] for a in fam)
                assert not good(f,z) and all(good(f,z^(1<<k))for k in bits(z))
                c[len(fam)]+=prod(map(len,fam))
                largest.setdefault(len(fam),(i,list(bits(z))))
                print(i,*[a[0] for a in fam],file=out)
            assert c[2]==sum(v.bit_count() for v in A[i].values())//2
            counts.update(c)
            sizes[max(c)]+=1
    print('by cardinality',sorted(counts.items()))
    print('roots by maximum obstruction',sorted(sizes.items()))
    for k,t in sorted(largest.items()):print(k,*t)
if __name__=='__main__':main()
