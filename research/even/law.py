"""law.py: the drawn futures against their exact law, pieces (7-bag from the unseen pieces) and hidden holes (weights 1,2,..,2,1 without the last one). Reads dump0 (usual draw) and dump1 (evenly spread) in the current folder: one line a future, printed by a copy of kite.rs with a print at `dealt.push`."""
import sys,re,collections as C,itertools
for f in ('dump0','dump1'):
    Pc=C.defaultdict(C.Counter); H=C.defaultdict(C.Counter); W=C.Counter(); L=C.defaultdict(C.Counter)
    for l in open(f):
        a=l.split(' ',2); mask=int(a[0]); q,h=re.findall(r'\[(.*?)\]',l)[:2]; q=tuple(map(int,q.split(','))); h=list(map(int,h.split(',')))
        g=int(l.split()[-1]); W[mask]+=1
        for j in range(1,min(6,len(q))): Pc[mask,j][q[j]]+=1
        L[mask][q[:3]]+=1
        H['1',h[0]][h[1]]+=1; H['2',h[1]][h[2]]+=1; H['3',h[2]][h[3]]+=1
    def law(mask,k):
        D=C.Counter()
        def go(m,p,t):
            if len(t)==k: D[t]+=p; return
            m=m or 127; b=[i for i in range(7) if m>>i&1]
            for x in b: go(m^1<<x,p/len(b),t+(x,))
        go(mask,1.,()); return D
    # triples: worst z and chi2 per freedom; first piece dealt evenly in both arms so compare shares within it
    X=n=0; worst=0
    for m,c in L.items():
        D=law(m,3); N=W[m]
        assert set(c)<=set(D),'impossible order'
        F=C.Counter(); 
        for t,k in c.items(): F[t[0]]+=k
        G=C.Counter()
        for t,p in D.items(): G[t[0]]+=p
        for t,p in D.items():
            e=F[t[0]]*p/G[t[0]]; X+=(c[t]-e)**2/e; n+=1; worst=max(worst,abs(c[t]-e)/e**.5)
        n-=len(G)
    print(f,sum(W.values()),'futures; orders of three unseen pieces: chi2 per freedom %.2f over %d, worst z %.1f'%(X/n,n,worst))
    for s in '123':
        X=n=0; w=0
        for (a,last),c in H.items():
            if a!=s: continue
            N=sum(c.values()); wt=[0 if x==last else 1 if x in(0,9) else 2 for x in range(10)]; T=sum(wt)
            assert c[last]==0
            for x in range(10):
                if wt[x]: e=N*wt[x]/T; X+=(c[x]-e)**2/e; n+=1; w=max(w,abs(c[x]-e)/e**.5)
            n-=1
        print('   hidden hole',s,'chi2 per freedom %.2f, worst z %.1f'%(X/n,w))
