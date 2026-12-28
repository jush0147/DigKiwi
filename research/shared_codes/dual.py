"""Check completeness by a separate CNF search, without transversal minimality pruning."""
from math import prod
from model import *

def missing(pos,neg,available):
    # A counterexample includes some member of every positive clause,
    # while each negative clause requires at least one omission.
    global calls
    calls+=1
    for c in neg:
        if c==0:return False
        if c&(c-1)==0:available&=~c
    if not pos:return True
    z=min((c&available for c in pos),key=int.bit_count)
    while z:
        b=z&-z
        z^=b
        available^=b
        if missing([c for c in pos if not c&b],
                   [c&~b for c in neg if c&(available|b)==c],available):return True
    return False

def main():
    global calls
    calls=0
    db=defaultdict(list)
    for s in open('target/blockers'):
        i,*w=map(int,s.split())
        db[i].append(sum(1<<v for v in w))
    assert db.keys()==F.keys()
    totals=Counter()
    maxima=defaultdict(list)
    for i,f in F.items():
        g=defaultdict(list)
        for w in bits(ALL):
            g[tuple(v for v in f if v>>w&1)].append(w)
        rep={min(a):len(a) for s,a in g.items() if s!=f}
        available=sum(1<<k for k in rep)
        neg=db[i]
        assert len(set(neg))==len(neg)
        for b in neg:
            assert b&available==b
            # Outside every face. For each selected word, a face misses just it.
            assert all(b&~v for v in f)
            assert {1<<k for k in bits(b)}<={b&~v for v in f}
            totals[b.bit_count()]+=prod(rep[k] for k in bits(b))
        maxima[max(map(int.bit_count,neg))].append(i)
        assert not missing([available&~v for v in f],neg,available),i
    print('compressed',sum(map(len,db.values())),'expanded',sorted(totals.items()))
    print('CNF nodes',calls,'missing 0')
    for k,v in sorted(maxima.items()):print(k,len(v),v if k>=4 else '-')
if __name__=='__main__':main()
