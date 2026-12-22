"""Exact payoff under the ideal rounded-hole kernel. No randomness."""
import sys, json, csv, itertools, statistics
from collections import Counter
from fractions import Fraction
from pathlib import Path

def size(mask,weights):
    return sum(w for j,w in enumerate(weights) if mask>>j&1)

def union(ms):
    t=0
    for m in ms:t|=m
    return t

def cover(masks):
    # Minimum number of rows attaining their OR. Dominated subsets are dispensable.
    ms=sorted(set(masks)-{0},key=lambda m:-m.bit_count())
    reach={0:0}
    for i,m in enumerate(ms):
        if any(m|k==k for k in ms[:i]):continue
        for k,z in list(reach.items()):
            reach[k|m]=min(reach.get(k|m,1000000),z+1)
    return reach[union(ms)]

def tableau(a,b):
    assert a['id']==b['id']
    g=len(a['holes'])
    xs=''.join(x for x in '0123456789' if x!=a['holes'][-1])
    qs=a['q'] if g==5 else a['tape'][g+2]
    domain=list(itertools.product(xs,qs))
    weights=[1 if x in '09' else 2 for x,q in domain]
    tabs=[]
    for cmd,cap,c,ends in b['plans']:
        masks=[]
        for path,cs,carry,keys in ends:
            m=sum(1<<j for j,(x,q) in enumerate(domain) if x+q in keys or x+carry in keys)
            masks.append(m)
        tabs.append((cmd,masks))
    return xs,qs,weights,tabs

def calc(a,b):
    xs,qs,w,tabs=tableau(a,b)
    den=sum(w)
    cost=lambda m:size(m,w)
    def part(parts,ms):
        return sum(max(cost(p&m) for m in ms) for p in parts)
    hole=[((1<<len(qs))-1)<<(i*len(qs)) for i in range(9)]
    piece=[sum(1<<(i*len(qs)+j) for i in range(9)) for j in range(len(qs))]
    unions=[union(ms) for cmd,ms in tabs]
    two=max((cost(x|y) for _,ms in tabs for x,y in itertools.combinations_with_replacement(ms,2)),default=0)
    best=max(map(cost,unions),default=0)
    fixed=byx=byq=0
    for _,ms in tabs:
        fixed=max(fixed,max(map(cost,ms)))
        byx=max(byx,part(hole,ms))
        byq=max(byq,part(piece,ms))
    clair=cost(union(unions))
    k=min((cover(ms) for _,ms in tabs if cost(union(ms))==best),default=0)
    assert 0<=fixed<=min(byx,byq)<=max(byx,byq)<=best<=clair<=den
    assert bool(best)==bool(k) and (k<=1)==(best==fixed)
    assert fixed<=two<=best and (k<=2)==(best==two)
    return dict(id=a['id'],g=len(a['holes']),draws=len(qs),den=den,choices=b['count'],
                old=len(tabs),ends=sum(len(ms) for _,ms in tabs),fixed=fixed,hole=byx,piece=byq,
                live=best,two=two,oracle=clair,k=k,clair_k=cover(unions))
def pairs(tag):
    with open(f'target/{tag}.jsonl') as a,open(f'target/{tag}.out') as b:
        for x,y in itertools.zip_longest(a,b):
            yield json.loads(x),json.loads(y)
def summary(rows,tag):
    with open(f'target/{tag}.csv','w') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
    for n in (0,3,4,5):
        r=[z for z in rows if n in (0,z['g'])]
        if not r:continue
        print('g',n,'N',len(r),'zeros',sum(z['choices'] for z in r),'old',sum(z['old']>0 for z in r),
              'any',sum(z['live']>0 for z in r),'plans',sum(z['old'] for z in r),'ends',sum(z['ends'] for z in r))
        for m in ['fixed','hole','piece','two','live','oracle']:
            av=sum(Fraction(z[m],z['den']) for z in r)/len(r)
            print(m, 'equal-root avg',float(av),'all',sum(z[m]==z['den'] for z in r))
        print('joint>fixed,>hole,>piece,oracle>joint',*[sum(z['live']>z[m] for z in r) for m in ['fixed','hole','piece']],sum(z['oracle']>z['live'] for z in r))
        for k in ['k','clair_k']:print(k,dict(sorted(Counter(z[k] for z in r).items())))
if __name__=='__main__':
    tag=sys.argv[1]
    summary([calc(a,b) for a,b in pairs(tag)],tag)
