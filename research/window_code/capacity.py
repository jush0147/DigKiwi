"""Conditional menus and optimum k-action expectation when only y is delayed."""
from fractions import Fraction
from cover import *
from evaluate import weight
import csv, math
from itertools import zip_longest


def curve(obj,x):
    # Each order-k policy picks k first moves in advance, then the best once y is known.
    v=table(obj)
    rows={tuple(weight(y)*a.get(10*x+y,0) for y in range(10)) for a in v.values()}
    front=[a for a in rows if not any(a!=b and all(i<=j for i,j in zip(a,b)) for b in rows)]
    full=sum(max(col) for col in zip(*front))
    out=[]
    for k in range(1,len(front)+1):
        out.append(max(sum(map(max,zip(*part))) for part in combinations(front,k)))
        if out[-1]==full:return out
    raise AssertionError()


def run():
    counts=defaultdict(Counter)
    total=Counter()
    clean=Counter()
    sample={199,1043,671}
    archive={}
    with open('target/rows') as src,open('../second_hole/points.csv') as ref,open('target/menus','w') as out:
        for i,(line,p) in enumerate(zip_longest(src,csv.DictReader(ref))):
            a=json.loads(line)
            volume=len(a['q'])
            total.update(y=9*volume,xy=volume,xyq=1)
            best=[0]*9
            top=0
            for key,k,rows,keys,ans in cover(a):
                size=ans.bit_count()
                counts[key][size]+=1
                if key=='y':
                    x,q=k
                    c=curve(a['data'][q],x)
                    assert len(c)==size
                    for j in range(9):
                        best[j]+=weight(x)*(272//(18-weight(x)))*c[min(j,size-1)]
                    if i==199 and x==7:
                        print('199 x=7 weight totals',c, 'out of',16*a['n'])
                if size>=2 and all(s&t for s,t in combinations(set(rows.values()),2)):
                    clean[key]+=1
                if key=='xyq':top=size
                if (i,key,k) in [(199,'y',(7,'S')),(199,'xy','S'),(1043,'xyq',None)]:
                    base=subset_min(rows.values())
                    disjoint=next(u for u in combinations(base,size) if all(not(s&t)for s,t in combinations(u,2)))
                    def ids(mask):
                        return [b.bit_length()-1 for b in bits(mask)]
                    archive[f'{i} {key}']={'keys':keys, 'representatives':ids(ans),
                        'sets':{str(j):ids(v)for j,v in sorted(rows.items())},
                        'proof':[str(min(j for j,v in rows.items() if v==r))for r in disjoint]}
            assert best[0]==int(p['blind']) and best[-1]==int(p['Y'])
            print(i,top,p['den'],*best,file=out)
    print('positive groups',dict(counts),'all',total,'pairwise insufficient',clean)
    with open('target/packing','w') as f:json.dump(archive,f,indent=1)
    rows=[list(map(int,l.split())) for l in open('target/menus')]
    print('limit k, average % Y, roots with a loss')
    for j in range(3,3+max(counts['y'])):
        v=sum(Fraction(r[j],r[2]) for r in rows)/len(rows)
        print(j-2,f'{float(v)*100:.8f}',sum(r[j]!=r[-1]for r in rows))


if __name__=='__main__':run()
