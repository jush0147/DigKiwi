import csv,glob,numpy as np
from scipy import stats
D='d/'
def load(p): return {r[0]:[float(x) for x in r[1:]] for f in glob.glob(p) for r in csv.reader(open(f))}
for n,p,ks in(('109',D+'109/research/leaf/results/',['plain','narrow','residual','more']),('113',D+'113/research/dense_leaf/results/',['plain','narrow','dense'])):
    A={k:load(p+k+'-*.csv') for k in ks};s=sorted(A[ks[0]]);X=np.array([[A[k][i] for i in s] for k in ks])
    for nm,o in(('piece',3),('garbage',4)):
        Z=X[:,:,o::2].mean(0);m=Z.mean(0);t=m/(Z.std(0,ddof=1)/len(Z)**.5);C=np.cov(Z.T);c=len(Z)*m@np.linalg.solve(C,m);print(n,nm,'seg mean',m.round(3),'t',t.round(1),'joint p %.2g'%stats.chi2.sf(c,6))
F={}
for f in glob.glob(D+'112s/research/batch/results/wall-*/wall.csv'):
    for r in csv.reader(open(f)):F[r[0],r[1],int(r[2]),int(r[3])]=float(r[5])
def ext(v):
    a,b,c=v;z=(c-b)/(b-a); return c+(c-b)*z/(1-z)
v=[np.mean([F['a2.bin','16:9:0:0:0:0:0:30',w,x] for x in range(950001,950006)]) for w in(20,60,180)];print('a2 5 seeds',v,ext(v),'fan10',v[2]-1.809)
q={k:np.array([r for r in csv.reader(open(D+f'114/research/rare/tilt/tail-{k}.csv'))],float)[:,5:] for k in(0,1,2,4)}
for k in(1,2,4):
    a,b=q[k][:,-1],q[0][:,-1];l=np.log(a.mean()/b.mean());se=(a.var(ddof=1)/40/a.mean()**2+b.var(ddof=1)/40/b.mean()**2)**.5;print('logdelta z/t78',k,[np.exp(l+x*se*c).round(2) for c in(stats.norm.ppf(1-.05/6),stats.t.ppf(1-.05/6,78)) for x in(-1,1)])
