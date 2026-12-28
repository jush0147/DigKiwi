"""Find all board-independent two-word collisions. Check by direct joint Bellman values."""
from score import *
from itertools import combinations

def transform(k,c):
    return 10*((k//10+c)%10)+(k%10+c)%10

def edges(family):
    m=union(family)
    return sum((m^union(v for v in family if v>>i&1))<<(i*100) for i in bits(m))

def build():
    rows=list(roots())
    panels={False:{},True:{}}
    for i,ms,cover,_,_ in map(json.loads,open('target/menus')):
        c=int(rows[i][1][1][-1])
        f=[int(s,16) for s in ms]
        panels[False][i]=edges(f)
        panels[True][i]=edges([sum(1<<transform(k,-c) for k in bits(v)) for v in f])
    checks=0
    with open('target/collisions','w') as out:
        for rel,panel in panels.items():
            unseen=union(panel.values())
            universe=valid(0) if rel else valid(0)|valid(1)
            missing=[(a,b) for a,b in combinations(bits(universe),2) if not unseen>>(100*a+b)&1]
            print('relative' if rel else 'absolute',unseen.bit_count()//2,'unseparated',missing,flush=True)
            assert missing==([(60,70),(70,90)] if rel else [])
            pool=[]
            while unseen:
                i=max(panel,key=lambda i:(unseen&panel[i]).bit_count())
                pool.append(i)
                _,case,res=rows[i]
                c=int(case[1][-1]) if rel else 0
                m,words,us,tree=data(case,res,'spare')
                @cache
                def score(q):return value(tree,us,q)
                for k in bits(unseen&panel[i]):
                    a,b=divmod(k,100)
                    if a>=b:continue
                    x,y=transform(a,c),transform(b,c)
                    assert m>>x&1 and m>>y&1
                    p,q,z=score(1<<x),score(1<<y),score((1<<x)|(1<<y))
                    assert z<p+q
                    print(int(rel),a,b,i,x,y,p,q,z,file=out)
                    checks+=1
                unseen&=~panel[i]
            print('witness roots',len(pool),flush=True)
    print('distinct checked pairs',checks)
    for i,seq in [(1662,[5,40,42,45,50,52]),
                  (835,[24,37,47,52,62,26,46,63,42,64,56,65]),
                  (919,[27,32,39,63,68,72,90,69,26,62,36,37])]:
        m,words,us,tr=data(*rows[i][1:],'spare')
        assert all(m>>k&1 for k in seq)
        single={k:value(tr,us,1<<k) for k in seq}
        for a,b in combinations(seq,2):
            assert value(tr,us,(1<<a)|(1<<b))<single[a]+single[b]
        print('pairwise incompatible',i,seq)

if __name__=='__main__':build()
