import numpy as np, glob
S='/tmp/claude-0/s/041741265600/scratchpad/review/a123/'
def load(d,names):
    seeds=open(d+'/seeds.txt').read().split(); Y={};Z={}
    for k in names:
        r={}
        for f in glob.glob(f'{d}/results/{k}-*.csv'):
            for l in open(f):
                q=l.strip().split(','); assert q[0] not in r; r[q[0]]=np.array(q[1:],float)
        assert set(r)==set(seeds)
        v=np.array([r[s] for s in seeds]); Y[k]=v[:,0]; Z[k]=np.stack([v[:,[3,5,7,9,11,13]].sum(1),v[:,[4,6,8,10,12,14]].sum(1)],1)
    return Y,Z
def rad(T,ts=300,a=.05):
    L=np.log(1/a**2); r=(L+np.log(L)+1)/ts; V=T*r+1
    return np.sqrt((V/r)*(np.log(V)+L))/T   # from mixture: S^2 = (t+1/r) (ln(tr+1)+2ln(1/a))
def solve(cxx,cxy):
    a,b,c=cxx[0],cxx[1],cxx[2]; D=a*c-b*b; D=np.where(D<=1e-12,np.inf,D)
    return (c*cxy[0]-b*cxy[1])/D,(a*cxy[1]-b*cxy[0])/D
def live(ya,yb,za,zb):
    """arrays (B,N) / (B,N,2). returns running mean, sd; prefix sums only"""
    B,N=ya.shape; T=np.arange(1,N+1); odd=np.arange(N)%2; C=lambda x:np.cumsum(x,1)
    co=[]; masks=[(odd==h)*1. for h in (0,1)]
    for w in masks:
        n=np.maximum(np.cumsum(w),1); xx=[0,0,0]; xy=[0,0]
        for u,x in((ya,za),(yb,zb)):
            u=u-180.; p,q=x[...,0],x[...,1]; sp,sq,su=C(p*w),C(q*w),C(u*w)
            xx[0]=xx[0]+C(p*p*w)-sp*sp/n; xx[1]=xx[1]+C(p*q*w)-sp*sq/n; xx[2]=xx[2]+C(q*q*w)-sq*sq/n
            xy[0]=xy[0]+C(p*u*w)-sp*su/n; xy[1]=xy[1]+C(q*u*w)-sq*su/n
        co.append(solve(xx,xy))
    d=ya-yb; e=za-zb; p,q=e[...,0],e[...,1]; s=0;ss=0
    for h in(0,1):
        w=masks[h]; a,b=co[1-h]
        s=s+C(d*w)-a*C(p*w)-b*C(q*w)
        ss=ss+C(d*d*w)+a*a*C(p*p*w)+b*b*C(q*q*w)-2*a*C(d*p*w)-2*b*C(d*q*w)+2*a*b*C(p*q*w)
    m=s/T; return m,np.sqrt(np.maximum(ss-T*m*m,0)/np.maximum(T-1,1))
def run(d):
    T=np.arange(1,d.shape[1]+1); m=np.cumsum(d,1)/T
    return m,np.sqrt(np.maximum(np.cumsum(d*d,1)-T*m*m,0)/np.maximum(T-1,1))
def first(m,sd,R,start=50):
    h=(np.abs(m)>sd*R)[:,start-1:]; i=h.argmax(1); return np.where(h.any(1),i+start,np.inf)
