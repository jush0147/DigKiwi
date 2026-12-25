import numpy as np, glob, sys, time
t0=time.time()
def load(D,names):
    seeds=[l.strip() for l in open(D+'/seeds.txt')]; o={}
    for k in names:
        r={}
        for f in glob.glob(f'{D}/results/{k}-*.csv'):
            for l in open(f):
                q=l.strip().split(','); r[q[0]]=[float(x) for x in q[1:]]
        v=np.array([r[s] for s in seeds]); o[k]=np.c_[v[:,0],v[:,3::2].sum(1),v[:,4::2].sum(1)]
    return o
def rad(M,ts=300,a=.05):
    t=np.arange(1,M+1); r=(-2*np.log(a)+np.log(-2*np.log(a))+1)/ts
    return np.sqrt(2*(t*r+1)/(t*t*r)*np.log(np.sqrt(t*r+1)/a))
M=12000; R=rad(M)
def path(A,B):
    # A,B: n x 3 (y,z1,z2) in playing order; coefficients refit at every look on the other parity half
    n=len(A); t=np.arange(1,n+1); od=t%2; E=A-B; c=[];C=[];Q=[]
    iu=[(0,0),(0,1),(0,2),(1,1),(1,2),(2,2)]
    for h in (0,1):
        w=(od==h).astype(float); k=np.maximum(np.cumsum(w),1); m={}
        for i,j in iu:
            m[i,j]=sum(np.cumsum(X[:,i]*X[:,j]*w)-np.cumsum(X[:,i]*w)*np.cumsum(X[:,j]*w)/k for X in (A,B))
        det=m[1,1]*m[2,2]-m[1,2]**2+1e-9
        c.append(((m[0,1]*m[2,2]-m[0,2]*m[1,2])/det,(m[0,2]*m[1,1]-m[0,1]*m[1,2])/det))
        C.append([np.cumsum(E[:,i]*w) for i in range(3)]); Q.append({(i,j):np.cumsum(E[:,i]*E[:,j]*w) for i,j in iu})
    s=q=0
    for h in (0,1):
        g=(1,-c[1-h][0],-c[1-h][1]); s=s+sum(g[i]*C[h][i] for i in range(3))
        q=q+sum((1 if i==j else 2)*g[i]*g[j]*Q[h][i,j] for i,j in iu)
    mu=s/t; return mu,np.sqrt(np.maximum(q-t*mu*mu,0)/np.maximum(t-1,1))
def stop(mu,sd):
    h=np.abs(mu[49:])>(sd*R[:len(mu)])[49:]; return h.argmax()+50 if h.any() else np.inf
D=sys.argv[1]; rng=np.random.default_rng(3)
qt=lambda v,f:np.sort(v)[int(f*len(v))]
for D,names,pairs in ((D+'/d109/research/leaf',('plain','narrow','residual','more'),[('narrow','plain'),('more','narrow'),('residual','plain'),('residual','narrow'),('more','residual'),('more','plain')]),):
    o=load(D,names)
    for a,b in pairs:
        A,B=o[a],o[b]; m,s=path(A,B); g,sd=m[-1],s[-1]; s0=np.array([stop(*path(A[p],B[p])) for p in (rng.permutation(3000) for _ in range(400))])
        s1=np.array([stop(*path(A[p],B[p])) for p in (rng.integers(3000,size=M) for _ in range(500))])
        k=(sd/g)**2; print(f'{a}-{b} gap {g:+.3f} se {sd/3000**.5:.3f} sd {sd:.2f} | shuffle med {qt(s0,.5):.0f} q90 {qt(s0,.9):.0f} never {np.mean(s0>3000):.1%} | boot med {qt(s1,.5):.0f} q90 {qt(s1,.9):.0f} never3000 {np.mean(s1>3000):.1%} mult {qt(s1,.5)/k:.1f} {qt(s1,.9)/k:.1f} P(<=15k) {np.mean(s1<=15*k):.1%}  t {time.time()-t0:.0f}s',flush=True)
