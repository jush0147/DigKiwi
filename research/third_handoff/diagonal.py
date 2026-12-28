"""Eight messages with x,z supplied to both ends. Check all 360 diagonal merges by raw payoffs."""
from game import *
from itertools import combinations

# Pair to identify among the nine legal y's when the visible endpoints coincide.
PAIRS=((0,5),(1,2),(2,3),(4,7))
RULE=(1,2,0,3,1,3,3,2,0,0)

def code(x,y,z):
    assert x!=y!=z
    if x==z:
        a,b=PAIRS[RULE[x]]
        if y==b:y=a
        omit={x,b}
    else:omit={x,z}
    return y-sum(v<y for v in omit)

def main():
    tests=[(x,a,b) for x in range(10) for a,b in combinations(range(10),2) if x not in (a,b)]
    p=np.array([101*x+10*a for x,a,b in tests])
    q=np.array([101*x+10*b for x,a,b in tests])
    group=np.array([80*x+8*z+code(x,y,z) if x!=y!=z else 0 for x,y,z in zip(X,Y,Z)])
    assert 0<=group.min() and group.max()<800
    assert len(set(group))==800
    fail={}
    for i,c,s,l,_,_ in roots():
        if not l:continue
        g=Game(c,s,l)
        live=g.stages(g.l)[0]
        joint=g.stages(g.l[:,:,p]+g.l[:,:,q])[0]
        assert g.score(group)==int(g.w@live)
        for j in np.flatnonzero(joint<live[p]+live[q]):
            fail.setdefault(tests[j],(i,int(live[p[j]]),int(live[q[j]]),int(joint[j])))
    with open('target/blocked','w') as out:
        for k,v in sorted(fail.items()):print(*k,*v,file=out)
    opts=[]
    for x in range(10):
        row={(a,b) for k,a,b in tests if k==x and (x,a,b) not in fail}
        opts.append(row)
        assert PAIRS[RULE[x]] in row
        print(x,sorted(row))
    # At these four endpoints the permitted pairs are mutually disjoint as sets of choices.
    for a,b in combinations((2,4,5,7),2):assert not opts[a]&opts[b]
    assert opts[7]=={(2,3)}
    print('forbidden',len(fail),'allowed',360-len(fail),'distinct merge pairs needed 4')
    print('rule',[PAIRS[j] for j in RULE])
if __name__=='__main__':main()
