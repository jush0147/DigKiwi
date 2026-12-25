import csv,numpy as np
D='/home/user/rv-audit-foundations/research/audit_foundations/findings/97/'
x={}
for r in csv.DictReader(open(D+'games.csv')): x[(r['batch'],r['block'],r['dice'],r['cell'])]=float(r['pieces'])
B=list(dict.fromkeys((k[0],k[1]) for k in x)); S=list(dict.fromkeys(k[2] for k in x)); C=['p0h0','p0h1','p1h0','p1h1']
X=np.array([[[x[b+(s,c)] for c in C] for s in S] for b in B]); print(X.shape,S,(X==999).sum(), 'range',X[X<999].min(),X[X<999].max())
rng=np.random.default_rng(1)
# all components through half mean squared differences: gamma(same what)
def comp(X,w):
    n,s,_=X.shape; X=X-X.mean((0,2),keepdims=True)
    # total: between-block differences => use weighted moments with mean removed, unbiased by U-statistics
    W=w.sum(); d=X-(w[:,None,None]*X).sum((0,))[None].mean(2,keepdims=True)/W
    V=np.einsum('bsc,bsc,b->',d,d,w)/(W*s*4)
    def gam(pairs): # semivariogram between two cells in the block with different dice
        t=0;m=0
        for i in range(s):
            for j in range(s):
                if i==j: continue
                for a,b in pairs: e=X[:,i,a]-X[:,j,b]; t+=(w*e*e).sum(); m+=W
        return t/m/2
    same=gam([(c,c) for c in range(4)]); hol=gam([(0,2),(2,0),(1,3),(3,1)]); pie=gam([(0,1),(1,0),(2,3),(3,2)]); non=gam([(0,3),(3,0),(1,2),(2,1)])
    R=1-same/V;H=1-hol/V;P=1-pie/V;N=1-non/V
    # contrast version: relative to no-share cells inside block (should be 0 in expectation)
    return np.array([R,H,P,N,R-H-P,R-H-P+N,(R-N),R-.0506])
def run(n,X):
    k=len(X);p=comp(X,np.ones(k)); b=np.array([comp(X,np.bincount(rng.integers(0,k,k),minlength=k).astype(float)) for _ in range(3000)])
    lo,hi=np.percentile(b,[2.5,97.5],axis=0); print(n,k)
    for a,v,l,h in zip(['R','H','P','none shared','M=R-H-P','M double diff','R-N','R-5.06'],p,lo,hi): print('  %-14s %5.1f [%5.1f,%5.1f]'%(a,100*v,100*l,100*h))
ok=(X[:,:4]<999).all((1,2)); run('4 new dice',X[ok,:4])
ok5=(X<999).all((1,2)); run('5 dice',X[ok5])
Y=X[ok,:4]; m=Y.max((1,2)); print('block of maxima',np.sort(m)[-6:]); run('drop the block with the longest game',Y[m<m.max()]); run('cap 200',np.minimum(X[:,:4],200))
print('corr same game per dice pair',np.round([np.corrcoef(Y[:,i].ravel(),Y[:,j].ravel())[0,1] for i in range(4) for j in range(i)],3))
# batch cluster bootstrap for R and M
bt=np.array([b[0] for b in B])[ok]; u=np.unique(bt); q=[]
for _ in range(2000):
    c=np.bincount(rng.integers(0,len(u),len(u)),minlength=len(u)); q.append(comp(Y,c[np.searchsorted(u,bt)].astype(float)))
print('cluster by batch',np.percentile(q,[2.5,97.5],axis=0)[:,[0,4,5]].round(3), len(u))
z=np.loadtxt(D+'v2/games.csv',delimiter=',',skiprows=1)[:,1:]; 
def icc(z):
    n,k=z.shape;z=z-z.mean(0);bms=k*z.mean(1).var(ddof=1);w=z-z.mean(1,keepdims=True);wms=(w**2).sum()/((n-1)*(k-1));return (bms-wms)/(bms+(k-1)*wms)
b=[icc(z[rng.integers(0,100,100)]) for _ in range(5000)]; print('V2',z.shape,z.max(),z.mean(0),icc(z),np.percentile(b,[2.5,97.5]),'two new dice only',np.corrcoef(z[:,1],z[:,2])[0,1])
