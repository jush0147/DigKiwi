import csv,glob,os,numpy as np
os.chdir('/tmp/claude-0/s/894924487635/scratchpad/audit/119/research')
g={}
for r in csv.DictReader(open('atlas/results/holes.csv')): g.setdefault(r['holes'],[]).append(int(r['locks']))
X=np.array([[int(c) for c in s] for s in g]);Y=np.array(list(g.values()),float);n=len(X)
rng=np.random.default_rng(7)
D=lambda X:np.stack([(abs(np.diff(X,axis=1))==i).sum(1) for i in range(1,10)],1).astype(float)
cr=lambda X:(abs(np.diff(X,axis=1))==1).sum(1)+(X[:,2:]==X[:,:-2]).sum(1)
def res(F,y): Z=np.c_[np.ones(len(y)),F];w=np.linalg.lstsq(Z,y,rcond=None)[0];return y-Z@w
def part(F,Y):
    # bias-corrected: residual cross-product/(n-p) is unbiased hole covariance NOT explained by F
    p=np.linalg.matrix_rank(np.c_[np.ones(len(Y)),F]); a=res(F,Y[:,0]);b=res(F,Y[:,1])
    C=np.cov(Y.T)[0,1]; return 1-(a@b/(len(Y)-p))/C, C
def jk(f,F,Y,k=100):
    o=rng.permutation(len(Y)); v=np.array([f(np.delete(F,o[i::k],0),np.delete(Y,o[i::k],0)) for i in range(k)]); return np.sqrt((k-1)/k*((v-v.mean(0))**2).sum(0))
F=D(X)[:,:8] # 9 counts sum to 99
for nm,Q in (('adjacent distances',F),('crowding',cr(X)[:,None].astype(float))):
    s=part(Q,Y);e=jk(lambda a,b:part(a,b)[0],Q,Y); print(nm,'unbiased share of hole variance %.3f se %.3f 95%% [%.3f %.3f]  C %.2f 2sd %.2f'%(s[0],e,s[0]-1.96*e,s[0]+1.96*e,s[1],2*s[1]**.5))
# pair bootstrap of the same statistic, naive p (bootstrap refits so is biased up): report half-0.5 rate
# skewness of hole effect
c=Y-Y.mean(0);C=np.cov(Y.T)[0,1];m3=((c[:,0]**2*c[:,1]).mean()+(c[:,1]**2*c[:,0]).mean())/2
B=[]
for _ in range(2000):
    i=rng.integers(0,n,n);z=Y[i]-Y[i].mean(0);B.append(((z[:,0]**2*z[:,1]).mean()+(z[:,1]**2*z[:,0]).mean())/2/np.cov(Y[i].T)[0,1]**1.5)
print('skew of hole effect %.2f'%(m3/C**1.5),np.percentile(B,[2.5,97.5]).round(2))
# honest selection: pick sequences by game A, look at game B
for q in (10,25,50):
    v=[Y[np.argsort(Y[:,a]+rng.random(n)*.01)[:q],1-a].mean()-Y[:,1-a].mean() for a in (0,1)]; print('best %d of 1000 by one game: other game saves %.2f'%(q,-np.mean(v)))
# width dependence, 128 seeds
S={r['seed']:r['holes'] for r in csv.DictReader(open('atlas/results/seed-holes.csv'))}
W=list(csv.DictReader(open('atlas/results/fewest.csv')));X1=np.array([[int(c) for c in S[r['seed']]] for r in W])
m=Y.mean(1);Z=np.c_[np.ones(n),F];w=np.linalg.lstsq(Z,m,rcond=None)[0];q=np.c_[np.ones(128),D(X1)[:,:8]]@w;vd=part(F,Y)[0]*C
print('distance part variance width 3000 %.2f; total var %.2f'%(vd,Y.var(ddof=1)))
for k in ('beam_600','beam_6000','beam_60000','beam_240000','atlas_1000000'):
    y=np.array([float(r[k]) for r in W]);sl=lambda i:np.polyfit(q[i],y[i],1)[0];b=[sl(rng.integers(0,128,128)) for _ in range(2000)]
    s=sl(np.arange(128)); V=y.var(ddof=1)
    print(k,'var %.2f slope on frozen distance formula %.2f [%.2f %.2f]; if formula fully transfers and hole share 27%%: distance/hole %.2f; with slope: %.2f'%(V,s,*np.percentile(b,[2.5,97.5]),vd/(.27*V),s*s*vd/(.27*V)),'crowd 2sd %.2f'%(2*np.polyfit(cr(X1),y,1)[0]*cr(X1).std()))
y6,y24=[np.array([float(r[k]) for r in W]) for k in ('beam_6000','beam_240000')]
print('gap 6000-240000 sd %.2f corr with formula %.2f, with crowding %.2f'%((y6-y24).std(),np.corrcoef(y6-y24,q)[0,1],np.corrcoef(y6-y24,cr(X1))[0,1]))
# N vs L: 4N=100+10L+R
print('L range given N: L=(4N-100-R)/10; sd(N)*0.4=%.2f'%(Y.std()*.4))
# claim 2
A={}
for f in glob.glob('dense_leaf/results/*.csv'):
    a=os.path.basename(f).rsplit('-',1)[0]
    for l in open(f): v=l.split(',');A.setdefault(v[0],{})[a]=int(v[1])
s=sorted(A);X3=np.array([[int(c) for c in S[i]] for i in s]);y=np.array([np.mean(list(A[i].values())) for i in s])
Z=np.c_[np.ones(len(s)),(abs(np.diff(X3,axis=1))==1).sum(1),(X3[:,2:]==X3[:,:-2]).sum(1)];w=np.linalg.lstsq(Z,y,rcond=None)[0];r=y-Z@w;Ci=np.linalg.inv(Z.T@Z);se=np.sqrt(np.diag(Ci@(Z.T*r**2)@Z@Ci))
print('legal: neighbour %.3f±%.3f back %.3f±%.3f'%(w[1],1.96*se[1],w[2],1.96*se[2]))
