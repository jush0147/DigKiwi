"""Lift contingent certificates to complete opening inputs using reverse graph paths."""
from collections import Counter,defaultdict
from fractions import Fraction
import lzma
import sys
sys.path.insert(0,'../dig_languages')
from bags import bags,compatible,weight,P

def rev_table():
    back=defaultdict(list)
    with lzma.open('../dig_languages/evidence/table.xz','rt') as f:
        for line in f:
            u,b,j,*z=map(int,line.split())
            for x,v,r in zip(z[::3],z[1::3],z[2::3],strict=True):
                if r:back[u|1<<j,v].append((u,b,P[j],str(x)))
    return back

def paths(back,u,b,h='',w=''):
    if u==0:
        assert b==0
        yield h,w
    else:
        for t,v,p,x in back[u,b]:
            if not h.startswith(x):
                yield from paths(back,t,v,x+h,p+w)

def openings():
    targets=defaultdict(lambda:defaultdict(set))
    for line in open('target/stats'):
        b,a,w,*_=line.split()
        targets[int(b)][a].add(w)
    index=defaultdict(list)
    for line in open('target/places'):
        v,m,b=map(int,line.split())
        if b in targets:index[b].append(v)
    assert all(len(index[b])==1 for b in targets)
    assert len({l[0] for l in index.values()})==len(index)
    words=compatible()
    back=rev_table()
    hit=defaultdict(dict)
    n=0
    for b,ts in targets.items():
        for a in ts:
            for h,w in paths(back,63,index[b][0],a):
                n+=1
                hit[h][b]=hit[h].get(b,0)|words[w]
    print('complete prefix paths',n,'distinct 9 holes',len(hit),'multiple boards',sum(len(z)>1 for z in hit.values()))
    hist=Counter()
    with open('target/openings','w') as f:
        for h,bs in sorted(hit.items()):
            used=0
            for b,m in sorted(bs.items()):
                assert not used&m,(b,h,(m&used).bit_count())
                used|=m
                size=2*len(targets[b][h[-3:]])
                hist[size]+=m.bit_count()
                print(h,b,m.bit_count(),size,hex(m),file=f)
    print('compatible second orders to number of (first bag,h)',sorted(hist.items()))
    total=mass=0
    for s in open('target/openings'):
        h,b,n,k,m=s.split()
        total+=int(n)*int(k)
        mass+=int(n)*int(k)*weight(h)
    for title,num,d in [('equal',total,10*9**8),('weighted',mass,18*16**8*17**8)]:
        den=len(bags)*5040*d
        q=Fraction(num,den)
        print(title,num,den,q,float(q),float(1/q))
if __name__=='__main__':openings()
