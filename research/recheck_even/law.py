"""law.py FILE..   The imagined futures against their exact law, written from the rules and not from the code under test.
A line: board, draw, world, bag, unseen pieces, last visible hole and four hidden ones. A world is turned into its choices: the rank of each piece among those left in the bag
(uniform, independent of everything before) and the holes (weights 1 2 2 2 2 2 2 2 2 1, not the last one). All single and joint shares of these choices are compared with the exact ones.
Worlds of a decision are dealt together, so the error is taken over whole decisions: z = mean / standard error of the sum of (indicator - exact probability)."""
import sys,numpy as np
W=np.array([1,2,2,2,2,2,2,2,2,1.])
P=np.array([[0 if x==b else W[x]/(18-W[b]) for x in range(10)] for b in range(10)])
bad=0
def report(name,D,k,cell,p,ncell):
    """cell: which of ncell cells each world is in; p: (worlds, ncell) exact probabilities or a constant"""
    N=np.bincount(D,minlength=k); m=np.zeros((k,ncell))
    np.add.at(m,(D,cell),1.)
    if np.ndim(p)==2: 
        for c in range(ncell): m[:,c]-=np.bincount(D,p[:,c],k)
    else: m-=N[:,None]*p
    m=m[N>0]; s=m.sum(0); v=(m**2).sum(0)**.5; ok=v>1e-9; z=np.where(ok,s/np.where(ok,v,1),0)
    if not ok.any(): return None
    e=np.abs(s).max()/N.sum(); return name,int(ok.sum()),np.abs(z).max(),(z[ok]**2).mean(),e
for f in sys.argv[1:]:
    raw=[l.split() for l in open(f)]
    did={}; dec=np.array([did.setdefault((r[0],r[1]),len(did)) for r in raw]); mask=np.array([int(r[3]) for r in raw]); w=np.array([int(r[2]) for r in raw])
    H=np.array([[int(c) for c in r[-1]] for r in raw]); Q=[r[4] if len(r)==6 else '' for r in raw]; L=max(map(len,Q))
    R=np.full((len(raw),L),-1); S=np.zeros((len(raw),L),int)
    for a,(q,m) in enumerate(zip(Q,mask)):
        m=int(m)
        for j,c in enumerate(q):
            m=m or 127; c=int(c)
            if not m>>c&1: bad+=1; break
            S[a,j]=bin(m).count('1'); R[a,j]=bin(m&((1<<c)-1)).count('1'); m^=1<<c
    bad+=int((H[:,1:]==H[:,:-1]).sum()); size=np.array([bin(m).count('1') for m in mask]); K=np.bincount(dec); out=[]
    print(f"{f.split('/')[-1]}: {len(raw)} futures, {len(did)} decisions, {sorted(set(K))} futures each, first piece dealt in turn: {bool((R[:,0]==w%S[:,0])[S[:,0]>0].all())}")
    print('  bag sizes',dict(zip(*np.unique(size,return_counts=True))),'; unseen pieces up to',L)
    n=len(did)
    def add(*a):
        r=report(*a); r and out.append(r)
    ph=[P[H[:,j]] for j in range(4)]
    for b in sorted(set(size)):
        I=size==b; D=dec[I]
        for j in range(1,L):
            J=I&(S[:,j]>0); 
            if J.sum()<1000: continue
            s=S[J,j][0]; add(f'bag {b}: piece {j+1}',dec[J],n,R[J,j],1/s,s)
            for i in range(j):
                t=S[J,i][0]; pr=R[J,i]*s+R[J,j]
                if i: add(f'bag {b}: pieces {i+1},{j+1}',dec[J],n,pr,1/(s*t),s*t)
                else: # the first is dealt in turn: exact share given it
                    p=np.zeros((J.sum(),s*t)); q=R[J,0]
                    for x in range(s): p[np.arange(len(q)),q*s+x]=1/s
                    add(f'bag {b}: pieces 1,{j+1}',dec[J],n,pr,p,s*t)
            for h in range(3):
                q=(ph[h][J][:,:,None]*(1/s)).repeat(s,2).reshape(J.sum(),-1); add(f'bag {b}: piece {j+1} with hidden hole {h+1}',dec[J],n,H[J,h+1]*s+R[J,j],q,10*s)
        J=I&(S[:,0]>0)
        if J.any():
            for h in range(3):
                s=S[J,0][0]; q=np.zeros((J.sum(),10*s)); 
                for x in range(10): q[np.arange(J.sum()),x*s+R[J,0]]=ph[h][J][:,x]
                add(f'bag {b}: piece 1 with hidden hole {h+1}',dec[J],n,H[J,h+1]*s+R[J,0],q,10*s)
        if S[I].shape[1]>3 and (S[I,3]>0).all():
            s=S[I][0]; q=np.zeros((I.sum(),s[1]*s[2]*s[3])); add(f'bag {b}: pieces 2,3,4',D,n,(R[I,1]*s[2]+R[I,2])*s[3]+R[I,3],1/(s[1]*s[2]*s[3]),s[1]*s[2]*s[3])
    for h in range(4): add(f'hidden hole {h+1}',dec,n,H[:,h+1],ph[h],10)
    for h in range(3):
        q=np.zeros((len(raw),100)); 
        for x in range(10): q[:,x*10:x*10+10]=ph[h][:,x:x+1]*P[x]
        add(f'hidden holes {h+1},{h+2}',dec,n,H[:,h+1]*10+H[:,h+2],q,100)
    q=(ph[0][:,:,None]*P[None]) 
    q13=np.einsum('ax,xy,yz->axz',ph[0],P,P).reshape(len(raw),100); add('hidden holes 1,3',dec,n,H[:,1]*10+H[:,3],q13,100)
    for h in range(2):
        q=np.zeros((len(raw),40)); u=w*4//K[dec]
        for x in range(10): q[np.arange(len(raw)),x*4+u]=ph[h][:,x]
        add(f'hidden hole {h+1} with the number of the world',dec,n,H[:,h+1]*4+u,q,40)
    cells=sum(o[1] for o in out); print(f'  impossible pieces or repeated holes: {bad}; {len(out)} tables, {cells} shares, mean z^2 {sum(o[1]*o[3] for o in out)/cells:.3f} (1 expected), largest |z| {max(o[2] for o in out):.2f}')
    for x in out:
        if x[0] in ('bag 7: pieces 4,5','bag 6: piece 3 with hidden hole 2','bag 6: pieces 2,3,4','bag 2: piece 3 with hidden hole 3'): print(f'    {x[0]}: largest |z| {x[2]:.2f} of {x[1]}')
    for kind,fn in (('pieces alone',lambda s:'hole' not in s),('holes alone',lambda s:s.startswith('hidden')),('pieces with holes',lambda s:' with hidden' in s)):
        o=[x for x in out if fn(x[0])]; c=sum(x[1] for x in o); t=max(o,key=lambda x:x[2]); print(f'    {kind}: {c} shares, mean z^2 {sum(x[1]*x[3] for x in o)/c:.3f}, largest |z| {t[2]:.2f} ({t[0]})')
