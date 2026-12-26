"""Astra 2. Cross-replica double differences on #129's four new dice."""
import csv,sys
from collections import defaultdict
from itertools import combinations
from fractions import Fraction as F
raw=defaultdict(lambda:defaultdict(dict))
for b,k,d,c,y in list(csv.reader(sys.stdin))[1:]:
    if d=='original':continue
    a=raw[b,k][d]
    assert c not in a
    a[c]=int(y)
dice=sorted(next(iter(raw.values())))
assert len(raw)==80 and len(dice)==4
assert all(sorted(rows)==dice for rows in raw.values())
blocks=[[[rows[d][k] for k in ['p0h0','p0h1','p1h0','p1h1']] for d in dice] for rows in raw.values()]
print('blocks',len(blocks),'failed cells',sum(z==999 for b in blocks for r in b for z in r))
def pairs(l):
    return F(sum(x*y for x,y in combinations(l,2)),6)
def calc(tag,bs):
    n=len(bs)
    flat=[z for b in bs for r in b for z in r]
    m=F(sum(flat),16*n)
    var=F(sum(x*x for x in flat),16*n)-m*m
    same=0
    rows=[]
    for b in bs:
        D=[a-b1-c+d for a,b1,c,d in b]
        same+=sum(pairs(col) for col in zip(*b))/4
        rows.append((F(sum(d*d for d in D),16),pairs(D)/4))
    fixed,stable=(sum(x)/n/var for x in zip(*rows))
    print(tag,n,'mean %.4f var %.4f same %.4f%%'% (m,var,100*(same/n-m*m)/var))
    print('  fixed %.4f%% cross %.4f%% difference %.4f%%'%(100*fixed,100*stable,100*(fixed-stable)))
    print('  cross numerator',sum(b for a,b in rows),'denominator',n*var)
    # Four leave-one-out cross-products conditional on the same kept blocks.
    for j in range(4):
        num=0
        for b in bs:
            d=[a-x-y+z for i,(a,x,y,z) in enumerate(b) if i!=j]
            num+=F(sum(u*v for u,v in combinations(d,2)),12)
        print('  omit',dice[j],'relative to full variance %.4f%%'%(100*num/(n*var)))
calc('complete',[b for b in blocks if all(y<999 for r in b for y in r)])
for c in (220,999):
    calc('cap'+str(c),[[[min(c,y) for y in r] for r in b] for b in blocks])
calc('atmost185',[[[int(y<=185) for y in r] for r in b] for b in blocks])
# Independent arithmetic for #129. Remove products from DISTINCT blocks.
def check(bs):
    n=len(bs)
    by=[[b[i] for b in bs] for i in range(4)]
    def avg(l):return sum(l,F(0))/len(l)
    def cov(i,j,perm):
        l,r=by[i],by[j]
        s=[sum(row) for row in l]
        t=[sum(row) for row in r]
        within=F(sum(a[k]*b[perm[k]] for a,b in zip(l,r) for k in range(4)),4*n)
        distinct=F(sum(s)*sum(t)-sum(x*y for x,y in zip(s,t)),16*n*(n-1))
        return within-distinct
    same=(0,1,2,3)
    total=avg([cov(i,i,same) for i in range(4)])
    def cross(perm):
        return avg([cov(i,j,perm) for i,j in combinations(range(4),2)])/total
    R,H,P=map(cross,[same,(2,3,0,1),(1,0,3,2)])
    print('#129 U-statistics R H P M',' '.join('%.5f%%'%(v*100) for v in (R,H,P,R-H-P)))
    assert [round(float(100*z),1) for z in (R,H,P,R-H-P)]==[23.3,11.6,2.5,9.2]
    v=avg([avg([x*x for t in rows for x in t])-avg([x for t in rows for x in t])**2 for rows in by])
    zz=[[a-y-z+d for a,y,z,d in b] for b in bs]
    print('#129 within-die denominator: fixed %.5f%% cross %.5f%%'%(
        100*avg([F(x*x,4) for row in zz for x in row])/v,100*avg([pairs(r)/4 for r in zz])/v))
check([b for b in blocks if all(y<999 for r in b for y in r)])
