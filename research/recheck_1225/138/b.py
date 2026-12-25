import numpy as np,os,glob
exec(open('../out138/a.py').read().split("print(P.shape")[0])
P=np.array(o['plain']);N=np.array(o['narrow']);i=lambda t:t-141
g=lambda f:[float(x) for x in open(f).read().split(',')[5:]]
Po=np.array([g(f) for f in sorted(glob.glob('research/rare/plain/C/*.txt'))]);No=np.array([g(f) for f in sorted(glob.glob('../out138/old/7*'))])
Pn=np.zeros((len(Po),21));Pn[:,2:]=Po[:,:19]
Pfull=np.vstack([P,Pn]);Nf=np.vstack([N,No]);print(Pn.shape,No.shape)
rng=np.random.default_rng(5);q=lambda x:np.round(np.nanpercentile(x,[2.5,50,97.5]),2)
def bt(X,B=40000):return X[rng.integers(0,len(X),(B,len(X)))].mean(1)
S=lambda p,t:(p[...,i(t+1)]/p[...,i(t)])**.86
Tf=lambda p,n:np.log(n[...,i(159)]/p[...,i(159)]*p[...,i(160)]/n[...,i(160)])
for nm,A,B in(('new',P,N),('old',Pn,No),('comb',Pfull,Nf)):
    a,b=A.mean(0),B.mean(0);da,db=bt(A),bt(B)
    print(nm,'T',round(Tf(a,b),2),q(Tf(da,db)))
    for t in(158,159,160):
        print('  ',t,'R',round(b[i(t)]/a[i(t)],2),q(db[:,i(t)]/da[:,i(t)]),'S',round(S(a,t),2),q(S(da,t)),'R/S',round(b[i(t)]/a[i(t)]/S(a,t),2),q(db[:,i(t)]/da[:,i(t)]/S(da,t)))
    print('   161 R',round(b[i(161)]/a[i(161)],2))
    if nm=='new':Tn=Tf(da,db)
    if nm=='old':print('new-old T',q(Tn-Tf(da,db)), ((Tn-Tf(da,db))<0).mean())
# per-arm new vs old means
for t in(159,160,161):
    for nm,A,B in(('plain',P,Pn),('narrow',N,No)):
        x,y=A[:,i(t)],B[:,i(t)];print(t,nm,'new/old %.2f z=%.2f'%(x.mean()/y.mean(),(x.mean()-y.mean())/np.hypot(x.std(ddof=1)/len(x)**.5,y.std(ddof=1)/len(y)**.5)))
# coverage: population = combined; draw 24/13, percentile bootstrap
tr={'R160':lambda a,b:b[...,i(160)]/a[...,i(160)],'R159':lambda a,b:b[...,i(159)]/a[...,i(159)],'R161':lambda a,b:b[...,i(161)]/a[...,i(161)],'T':Tf,'RS':lambda a,b:b[...,i(160)]/a[...,i(160)]/S(a,160)}
c={k:[0,0,0] for k in tr};M=3000
true={k:f(Pfull.mean(0),Nf.mean(0)) for k,f in tr.items()}
for _ in range(M):
    A=Pfull[rng.integers(0,len(Pfull),24)];B=Nf[rng.integers(0,len(Nf),13)]
    da,db=bt(A,600),bt(B,600)
    for k,f in tr.items():
        l,h=np.percentile(f(da,db),[2.5,97.5]);c[k][0]+=l<=true[k]<=h;c[k][1]+=l>true[k];c[k][2]+=h<true[k]
for k in c:print('cover',k,np.round(np.array(c[k])/M,3),'(cover, too high, too low)')
# time vs value
import re
for w in('plain','narrow'):
    s=[l.split()[1] for l in open(D+'seeds.txt') if l.startswith(w)];X=[];Y=[];Z=[]
    for k in s:
        f=f'{D}{w}/{k}.txt'
        if os.path.exists(f):
            v=open(f).read().split(',');X.append(float(open(f[:-3]+'cpu').read().split(',')[0]));Y.append(float(v[5+19]));Z.append(float(v[1]))
    r=lambda x:np.argsort(np.argsort(x));print(w,'rank corr cpu~P160',np.corrcoef(r(X),r(Y))[0,1],'mean eff openings',np.mean(Z),'sum',sum(Z))
# plain prefix truncated for balance / T sensitivity to group count
