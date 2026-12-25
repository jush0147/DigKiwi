import csv,glob,numpy as np,sys
D={};tried=0;first={};seed={}
for f in glob.glob('w126/research/variance/results/*.csv'):
  for r in csv.reader(open(f)):
    if r[0]=='B': D.setdefault((r[1],int(r[2])),{})[int(r[3])]=np.array(r[4:],float).reshape(2,6)
    elif r[0]=='E': tried+=int(r[2])
K=sorted(D); A=np.array([[D[k][b] for b in range(8)] for k in K]) #n,8,2,6
sd=np.array([k[0] for k in K]); N=len(K); G=184*N/tried; print(N,tried,G)
def st(bl,k):
  s=A[:,bl,k].sum(1);n=64*len(bl)
  m=s[:,:2]/n; v=(s[:,2:4]-n*m**2)/(n-1); return m[:,0]-m[:,1],v[:,0]-v[:,1]
rng=np.random.default_rng(7); IX=rng.integers(N,size=(10000,N))
def ci(x,f=lambda z:z):
  b=f(x[IX].mean(1)); return '%.4f [%.4f,%.4f]'%(f(x.mean()),*np.percentile(b,[2.5,97.5]))
H=[(list(range(4)),list(range(4,8))),(list(range(4,8)),list(range(4)))]
for k in (1,0):
  print('=== locks',(10,20)[k])
  E=[(st(a,k),st(b,k)) for a,b in H]
  mf,vf=st(list(range(8)),k); print('first minus second mean',ci(mf),'var',ci(vf))
  for nm,EE in (('h1->h2',E[:1]),('both',E)):
    av=lambda fn:np.mean([fn(*x[0],*x[1]) for x in EE],0)
    print(nm,'wilder-tamer mean',ci(av(lambda m,v,M,V:np.sign(v)*M)))
    print(nm,'always wilder - first: mean',ci(av(lambda m,v,M,V:np.where(v<0,-M,0))),'var',ci(av(lambda m,v,M,V:np.where(v<0,-V,0))),'switch %.2f'%av(lambda m,v,M,V:v<0).mean())
    for sl in (2.1,2.9):
      t=np.log(sl)/.54;w=(t,t*t/2); ex=lambda z:np.exp(G*z)
      S=lambda M,V:w[0]*M+w[1]*V
      print(' slope',sl)
      print('  wilder vs first, times/game',ci(av(lambda m,v,M,V:np.where(v<0,-S(M,V),0)),ex))
      print('  meanpick vs first',ci(av(lambda m,v,M,V:np.where(m<0,-S(M,V),0)),ex))
      print('  raw rule vs meanpick',ci(av(lambda m,v,M,V:(np.sign(S(m,v))-np.sign(m))/2*S(M,V)),ex))
      print('  fixed shrink .84/.61 vs meanpick',ci(av(lambda m,v,M,V:(np.sign(S(.84*m,.61*v))-np.sign(m))/2*S(M,V)),ex))
      def cv(m,v,M,V,ic,mode):
        out=np.zeros(N);base=np.zeros(N)
        for s in set(sd):
          tr=sd!=s;te=~tr
          X=np.c_[m,v,np.ones(N)] if ic else np.c_[m,v]
          if mode=='sep':
            pm=(m[tr]@M[tr])/(m[tr]@m[tr])*m; pv=(v[tr]@V[tr])/(v[tr]@v[tr])*v
          else:
            pm=X@np.linalg.lstsq(X[tr],M[tr],rcond=None)[0]; pv=X@np.linalg.lstsq(X[tr],V[tr],rcond=None)[0]
          out[te]=np.sign(S(pm,pv))[te]; base[te]=np.sign(pm)[te]
        return out,base
      for ic,mode in ((0,'sep'),(0,'joint'),(1,'joint')):
        f=lambda m,v,M,V:(cv(m,v,M,V,ic,mode)[0]-np.sign(m))/2*S(M,V)
        g=lambda m,v,M,V:(cv(m,v,M,V,ic,mode)[1]-np.sign(m))/2*S(M,V)
        h=lambda m,v,M,V:(cv(m,v,M,V,ic,mode)[0]-cv(m,v,M,V,ic,mode)[1])/2*S(M,V)
        d=lambda m,v,M,V:(cv(m,v,M,V,ic,mode)[0]-np.sign(S(m,v)))/2*S(M,V)
        print('  CV',mode,'ic',ic,'vs raw mean:',ci(av(f),ex),'| its mean only vs raw mean:',ci(av(g),ex),'| rule vs own mean:',ci(av(h),ex),'| rule vs raw rule:',ci(av(d),ex))
