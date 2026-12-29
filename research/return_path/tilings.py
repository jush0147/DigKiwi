"""Two independent exhaustive counts, including translations and inventory."""
from itertools import combinations, permutations, product
from collections import Counter,defaultdict
from pathlib import Path
import json

def shift(a,y,x):
    return frozenset((i+y,j+x)for i,j in a)
def offset(a):
    return -min(i for i,j in a),-min(j for i,j in a)
def norm(a):
    return shift(a,*offset(a))
def shapes():
    rules=json.loads((Path(__file__).resolve().parents[2]/'support/guideline.json').read_bytes())
    out={}
    for p,m in rules['minos'].items():
        a=m['coords']
        for _ in range(4):
            assert out.setdefault(norm(a),p)==p
            a=[(-x,y)for y,x in a]
    return out

def covering(F,v):
    for a,p in F.items():
        for y,x in a:yield shift(a,v[0]-y,v[1]-x),p

def direct(F):
    # P,Q are alternative first placements. Complete P with B. At least
    # one cell of Q fixes a point on B. U minus Q must be the other tile.
    out=defaultdict(set)
    tested=0
    for P,p in F.items():
        for Q,q in set(s for u in P for s in covering(F,u)):
            if P==Q:continue
            tested+=1
            for B,t in covering(F,min(Q-P)):
                if P&B or not Q-P<=B:continue
                A=(P|B)-Q
                u=F.get(norm(A))
                if u and sorted((p,t))==sorted((q,u)):
                    out[P,Q].add(P|B)
    return out,tested

def animals():
    # Generate every connected set by adding a cell at an exposed edge.
    level={frozenset([(0,0)])}
    for n in range(2,9):
        level={norm(a|{v})for a in level for y,x in a
               for v in ((y+1,x),(y-1,x),(y,x+1),(y,x-1))if v not in a}
        if n==4:four=level
    return four,level
def inverse(F):
    four,level=animals()
    assert set(F)==four and len(level)==2725
    out=defaultdict(set)
    hist=Counter()
    cases=[]
    for U in level:
        # Anchor a partition with the lexicographically smallest cell.
        a=sorted(U)
        by=defaultdict(list)
        for triple in combinations(a[1:],3):
            P=frozenset((a[0],*triple))
            B=U-P
            if norm(P)not in four or norm(B)not in four:continue
            inv=''.join(sorted([F[norm(P)],F[norm(B)]]))
            by[inv].append((P,B))
        for inv,parts in by.items():
            hist[len(parts)]+=1
            if len(parts)<2:continue
            cases.append(dict(types=inv,union=sorted(U),splits=sorted(sorted(a)for a,b in parts)))
            for first,second in permutations(parts,2):
                for P,Q in product(first,second):
                    assert P&Q and P!=Q
                    out[norm(P),shift(Q,*offset(P))].add(shift(U,*offset(P)))
    return out,hist,sorted(cases,key=lambda v:(v['types'],v['union']))
def main():
    F=shapes()
    a,n=direct(F)
    b,h,c=inverse(F)
    assert a==b and max(map(len,a.values()))==1 and max(h)==2
    overlap=Counter(''.join([F[P],F[norm(Q)]])for P,Q in a)
    print(json.dumps(dict(oriented_shapes=len(F),overlapping_pairs=n,completable_pairs=len(a),
              max_unions=max(map(len,a.values())),by_first_types=dict(sorted(overlap.items())),
              octominoes=2725,partitions=dict(sorted(h.items())),ambiguous=c),separators=(',',':')))
if __name__=='__main__':main()
