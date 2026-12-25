import csv,glob,numpy as np
D='d/research/'; g=np.random.default_rng(3)
# 4000-block published cross data
x4=x=np.array([[float(v) for v in l.split(',')[1:]] for f in glob.glob(D+'luck/results/cross/*.csv') for l in open(f) if l.count(',')==4]); x4=x=x[(x<999).all(1)]
def hp(x):
    d=x-x.mean();V=(d**2).mean(); h=(d[:,0]*d[:,2]+d[:,1]*d[:,3]).mean()/2/V; p=(d[:,0]*d[:,1]+d[:,2]*d[:,3]).mean()/2/V; n=(d[:,0]*d[:,3]+d[:,1]*d[:,2]).mean()/2/V
    z=(x[:,0]-x[:,1]-x[:,2]+x[:,3])/2; return np.array([h,p,h+p,1-h-p,(z*z).mean()/V,n,V])
b=np.array([hp(x[g.integers(0,len(x),len(x))]) for _ in range(1500)]); print('cross',len(x),hp(x).round(4)); print(np.percentile(b,[2.5,97.5],axis=0).round(4))
# combine: M = R - (H+P published)
exec(open('g97.py').read().split("ok5=")[0].split("rng=np.random")[0]); 
Y=X[(X[:,:4]<999).all((1,2)),:4]
def R(Y):
    d=Y-Y.mean((0,2),keepdims=True);V=(d**2).mean(); s=[(d[:,i]*d[:,j]).mean() for i in range(4) for j in range(4) if i!=j]; return np.mean(s)/V
r=np.array([R(Y[g.integers(0,len(Y),len(Y))]) for _ in range(1500)])
for n,j in (('author H+P',2),):
    m=r-b[:,j]; print('M using 4000-block',n,R(Y)-hp(x4)[j],np.percentile(m,[2.5,97.5]))
m=r-(1-b[:,4]);print('M using within-block double diff share',R(Y)-(1-hp(x4)[4]),np.percentile(m,[2.5,97.5]))
# 108
D='d/research/';s=[];G=[];H=[]
for f in glob.glob(D+'autopsy/results/autopsy-*.csv'):
    for q in csv.reader(open(f)):
        if q[1]=='end': continue
        p=[int(v) for v in q[7].split()]; v=[[float(u) for u in w.split(':')] for w in q[8].split()]
        s.append(q[0]);G.append([v[i][1] for i in p])
G=np.array(G);seeds=open(D+'autopsy/seeds.txt').read().split(); I=np.array([seeds.index(i) for i in s]);S=np.zeros((len(seeds),G.shape[1]));np.add.at(S,I,G)
W=g.multinomial(len(seeds),np.ones(len(seeds))/len(seeds),size=10000); T=np.vstack([S.sum(0),W@S]);n=np.r_[len(G),W@np.bincount(I,minlength=len(seeds))]
def ci(k,v): print('  %-28s %.4f [%.4f,%.4f]'%(k,v[0],*np.percentile(v[1:],[2.5,97.5])))
print('108',len(seeds),len(G)); ci('rollouts',T[:,1]/n); ci('rest after x16',(T[:,1]-T[:,5])/n)
for k,i in dict(wide=8,deep=9,narrow=11,resid=12,x64=6).items(): ci(k+' share of rest',(T[:,i]-T[:,5])/(T[:,1]-T[:,5]))
ci('x64 share of all',T[:,6]/T[:,1]); ci('narrow leaves /board',(T[:,1]-T[:,11])/n); ci('narrow leaves share of rest',(T[:,1]-T[:,11])/(T[:,1]-T[:,5]))
# value (narrow, resid) vs search on the rest
ci('narrow-wide',(T[:,11]-T[:,8])/n)
# 106
ss=open(D+'price/seeds.txt').read().split()
for w,k in (('wide',ss[:64]),('own',ss[64:])):
    S=np.zeros((64,8))
    for f in glob.glob(D+f'price/results/boards/{w}-*.csv'):
        for q in csv.reader(open(f)):
            if q[1]!='end': S[k.index(q[0])]+=[1]+[float(v) for v in q[3:]]
    W=g.multinomial(64,np.ones(64)/64,size=10000);T=np.vstack([S.sum(0),W@S]);print('106',w,S[:,0].sum());ci('A',T[:,2]/T[:,0]);ci('(B-C)/A',(T[:,4]-T[:,7])/T[:,2]);ci('C/A',T[:,7]/T[:,2])
