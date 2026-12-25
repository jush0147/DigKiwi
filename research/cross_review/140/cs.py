import glob,gzip,numpy as np
R='/home/user/rv-adaptive-worlds/research/adaptive_worlds/games/'
seeds=open('seeds.txt').read().split()
def rd(fs): return {l.split(',')[0]:np.array([float(v) for v in l.strip().split(',')[1:]]) for f in fs for l in open(f)}
new=rd([R+'luck.csv']); mv=[l.split('|')[0].split(',') for l in gzip.open(R+'moves.gz','rt')]
P={k:rd(glob.glob(f'pub/{k}-*.csv')) for k in ('dense','narrow','plain')}
nl=[l.split(',')[0] for l in open(R+'luck.csv')]
print('order==seeds prefix',nl==seeds[:len(nl)],len(nl),'moves',len(mv),[m[0] for m in mv][:len(nl)]==nl, 'locks agree',all(float(m[1])==new[m[0]][0] for m in mv if m[0] in new))
print('mean futures',np.mean([float(m[2]) for m in mv]))
S=seeds[:len(nl)]
r2=(-2*np.log(.05)+np.log(-2*np.log(.05))+1)/300
rad=lambda n: np.sqrt(2*(n*r2+1)/(n*n*r2)*np.log(np.sqrt(n*r2+1)/.05))
def z(v): return np.array([v[3::2].sum(),v[4::2].sum()])
def look(n,A,Bn,luck=True,seeds=S):
    ya=np.array([A[s][0] for s in seeds[:n]]);yb=np.array([Bn[s][0] for s in seeds[:n]])
    za=np.array([z(A[s]) for s in seeds[:n]]);zb=np.array([z(Bn[s]) for s in seeds[:n]])
    d=ya-yb
    if luck:
        h=np.arange(n)%2; e=np.zeros(n)
        for k in (0,1):
            t=h!=k; X=np.vstack([za[t]-za[t].mean(0),zb[t]-zb[t].mean(0)]);Y=np.r_[ya[t]-ya[t].mean(),yb[t]-yb[t].mean()]
            w=np.linalg.lstsq(X,Y,rcond=None)[0]; e[~t]=d[~t]-(za-zb)[~t]@w
        d=e
    m,s=d.mean(),d.std(ddof=1); return m,s,m-s*rad(n),m+s*rad(n),m-1.96*s/n**.5,m+1.96*s/n**.5
n=473
ya=np.array([new[s][0]-P['dense'][s][0] for s in S]);dz=np.array([z(new[s])-z(P['dense'][s]) for s in S])
w=np.linalg.lstsq(np.c_[np.ones(n),dz],ya,rcond=None)[0]; d=ya-dz@w[1:]; print('own regression on diff',d.mean(),d.std(ddof=3)); d=d-d.mean()
T=np.arange(1,n+1); R_=np.array([rad(t) for t in T]); rng=np.random.default_rng(5); c=u=0; N=20000
for _ in range(N):
    x=d[rng.integers(n,size=n)]; m=np.cumsum(x)/T; sd=np.sqrt((np.cumsum(x*x)-T*m*m)/np.maximum(T-1,1)); h=m+sd*R_<0; g=m-sd*R_>0
    c+=(h[49:]|g[49:]).any(); u+=h[49:].any()
print('ever miss either side',c/N,'upper side (any bar falsely passed)',u/N)
