import sys,glob,os,numpy as np,time
t0=time.time()
def load(p):
    out=[]
    for l in open(p):
        f=l.rstrip('\n').split('|')
        B=[tuple(map(int,x.split(':'))) for x in f[1].split()]
        fu=f[2:]
        if len(fu)<480: out.append(None); continue
        pos={a:i for i,(a,_) in enumerate(B)}
        X=np.zeros((480,len(B)))
        for j,w in enumerate(fu[:480]):
            for y in w.split():
                a,c=y.split(':'); X[j,pos[int(a)]]=float(c)
        out.append((np.array([b for _,b in B],float),X))
    return out
def pick(S,B,n): return int(np.argmax(100*S+B*(0.001+15*n)))
def adapt(X,B,c=2,free=30,cap=192):
    n=8
    while True:
        k=pick(X[:n].sum(0),B,n)
        if n>=cap: return k,n
        g=100*X[:n]+15*B
        d=g[:,[k]]-g
        if np.all(np.delete(c*d.std(0,ddof=1)/np.sqrt(n)-d.mean(0),k)<=100*free): return k,n
        n+=4
names=['f12','f24','f48','f16','ad']
R={}
for p in sorted(glob.glob('d/raw/*.txt')):
    s=int(os.path.basename(p)[:-4]); G=[];odd=[]
    for r in load(p):
        if r is None: G.append([0]*5+[0]*5+[0]); continue
        B,X=r
        ks=[(pick(X[:n].sum(0),B,n),n) for n in (12,24,48,16)]+[adapt(X,B)]
        q=X[192:].mean(0)+.15*B
        q2=X[192:].mean(0)  # without bonus
        G.append([q[k]-q[ks[2][0]] for k,_ in ks]+[n for _,n in ks]+[q2[ks[4][0]]-q2[ks[2][0]]])
    R[s]=np.array(G,float)
np.save('R16.npy',R,allow_pickle=True)
def rep(name,ss):
    S=np.array([np.r_[R[s].sum(0),len(R[s])] for s in ss]); m=S.sum(0); rng=np.random.default_rng(77)
    ix=rng.integers(len(ss),size=(20000,len(ss))); T=S[ix].sum(1)
    print(name,len(ss),'games',int(m[-1]),'locks')
    for i,n in enumerate(names):
        t=T[:,i]/T[:,-1]; r=S[:,i]-m[i]/m[-1]*S[:,-1]; se=np.sqrt((r**2).sum()*len(ss)/(len(ss)-1))/m[-1]
        print(f'  {n:4s} {m[i]/m[-1]:+.3f} [{np.percentile(t,2.5):+.3f},{np.percentile(t,97.5):+.3f}] normal[{m[i]/m[-1]-1.96*se:+.3f},{m[i]/m[-1]+1.96*se:+.3f}] fut {m[5+i]/m[-1]:.2f} P(<-0.5)={np.mean(t<-.5):.4f}')
    t=T[:,0]; print('  nobonus ad',m[10]/m[-1])
A=sorted(R)
odd=[s for s in A if s<880300 and s%2 and s!=880001]; ev=[s for s in A if s<880300 and s%2==0]; re=[s for s in A if s>880300]
print('missing', sorted(set(range(880001,880204))-set(A)), sorted(set(range(880301,A[-1]+1))-set(A)),time.time()-t0)
ss=ev+re; S=np.array([np.r_[R[s].sum(0),len(R[s])] for s in ss]); ix=np.random.default_rng(3).integers(len(ss),size=(20000,len(ss))); T=S[ix].sum(1)
for a,b in ((4,3),(4,1),(4,2)):
    t=(T[:,a]-T[:,b])/T[:,-1]; print(a,b,(S[:,a]-S[:,b]).sum()/S[:,-1].sum(),np.percentile(t,[2.5,97.5]))
