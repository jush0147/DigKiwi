"""Policy values over paired holes and progressively revealed draw letters."""
from collections import Counter,defaultdict
from functools import cache
from fractions import Fraction
from itertools import product
import json,csv

def draws(rem,n):
    if n==0:return ['']
    if not rem:rem='IJLOSTZ'
    return [p+w for p in rem for w in draws(rem.replace(p,''),n-1)]

def union(xs):
    m=0
    for x in xs:m|=x
    return m

def bits(m):
    while m:
        u=m&-m
        yield u.bit_length()-1
        m^=u

def wt(x):return 1 if x in (0,9) else 2
w=[wt(x)*wt(y)*(272//(18-wt(x))) for x in range(10) for y in range(10)]
@cache
def weight(m):return sum(w[i] for i in bits(m))
@cache
def valid(c):
    return sum(1<<(10*x+y) for x in range(10) for y in range(10) if c!=x!=y)
def roots():
    for i,(case,res) in enumerate(zip(map(json.loads,open('target/input')),map(json.loads,open('target/paths')),strict=True)):
        tag,h,b,tape,rem,left=case
        assert tag==res[0]
        yield i,case,res

def data(case,res,mode):
    tag,h,b,tape,rem,left=case
    words=draws(rem,len(h)-3)
    m=valid(int(h[-1]))
    assert weight(m)==(18-wt(int(h[-1])))*272
    tree={}
    for j,(hist,tbl) in enumerate(res[3]):
        assert len(words)==len(tbl)
        spent=len(hist)>len(h)
        if spent and mode in ('zero','late'):continue
        masks=[]
        for s in tbl:
            z,p,q=map(lambda v:int(v,16),s)
            assert not ((z|p|q)&~m)
            assert not spent or not(p|q)
            masks.append(z if mode in ('zero','early') else z|p|q)
        if not any(masks):continue
        a,b=[(p,d,tuple(rows)) for p,d,rows in hist[:2]]
        tree.setdefault(a,{}).setdefault(b,{})[j]=masks
    by_u=defaultdict(list)
    for j,s in enumerate(words):by_u[s[:1]].append(j)
    return m,words,list(by_u.values()),tree

def value(tree,us,cell,cut=3):
    # Old moves do not see either coordinate inside a cell. At cut=1,2 reveal
    # the exact pair after that many locks. cut=3 denotes the last old dig.
    best=0
    for a,subs in tree.items():
        total=0
        for uu in us:
            scores=[]
            if cut==1:
                vec=[[union(z[i] for z in routes.values()) for i in uu] for routes in subs.values()]
                total+=sum(w[k]*max(sum((m>>k)&1 for m in row) for row in vec) for k in bits(cell))
                continue
            for routes in subs.values():
                n=0
                for i in uu:
                    if cut==2:n+=weight(cell&union(z[i] for z in routes.values()))
                    else:n+=max(weight(cell&z[i]) for z in routes.values())
                scores.append(n)
            total+=max(scores)
        best=max(best,total)
    return best

def metrics(case,res,mode):
    m,words,us,tree=data(case,res,mode)
    fixed=value(tree,us,m)
    xonly=sum(value(tree,us,m&(1023<<10*x)) for x in range(10))
    yonly=sum(value(tree,us,m&(((1<<100)-1)//1023<<y)) for y in range(10))
    after1=value(tree,us,m,1)
    after2=value(tree,us,m,2)
    live=sum(value(tree,us,1<<k) for k in bits(m))
    oracle=sum(weight(union(z[i] for sub in tree.values() for routes in sub.values() for z in routes.values())) for i in range(len(words)))
    den=weight(m)*len(words)
    assert fixed<=after2<=after1<=live<=oracle<=den
    assert fixed<=min(xonly,yonly)<=max(xonly,yonly)<=live
    return [fixed,xonly,yonly,after2,after1,live,oracle]

cols='fixed x y after2 after1 live oracle'.split()
modes='zero late early spare'.split()
def main():
    tab=[]
    counts=Counter()
    for i,case,res in roots():
        tag,h,b,tape,rem,left=case
        counts['calls']+=res[1]
        counts['old']+=res[2]
        counts['positive_paths']+=len(res[3])
        counts['old_roots']+=bool(res[2])
        d=dict(idx=i,game=tag[1]+(128 if tag[0]=='prep_timing' else 0),t=tag[2],g=len(h),
               den=weight(valid(int(h[-1])))*len(draws(rem,len(h)-3)))
        for mode in modes:
            for c,v in zip(cols,metrics(case,res,mode),strict=True):d[mode+'_'+c]=v
        for c in cols:
            assert d['zero_'+c]<=min(d['late_'+c],d['early_'+c])<=max(d['late_'+c],d['early_'+c])<=d['spare_'+c]
        tab.append(d)
    print(sorted(counts.items()))
    with open('target/values.csv','w') as f:
        out=csv.DictWriter(f,list(tab[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(tab)
    for g in [0,3,4,5]:
        rows=[r for r in tab if g in (0,r['g'])]
        print('g',g,'n',len(rows))
        for mode in modes:
            print(mode)
            for c in cols:
                k=mode+'_'+c
                mean=sum(Fraction(r[k],r['den']) for r in rows)/len(rows)
                print(c,'positive',sum(r[k]>0 for r in rows),'perfect',sum(r[k]==r['den'] for r in rows),
                      'below live',sum(r[k]<r[mode+'_live'] for r in rows),f'{float(mean)*100:.8f}%')
    for a,b in [('spare_live','spare_fixed'),('spare_live','spare_x'),('spare_live','spare_after1'),
                ('spare_live','early_live'),('spare_live','late_live'),('spare_oracle','spare_live')]:
        z=[(Fraction(r[a]-r[b],r['den']),r['idx']) for r in tab]
        print(a,b,'positive',sum(v>0 for v,i in z),'games',len({tab[i]['game'] for v,i in z if v>0}),
              'top',sorted(z,reverse=True)[:4])
if __name__=='__main__':main()
