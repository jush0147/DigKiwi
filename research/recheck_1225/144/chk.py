import glob,numpy as np
B={};tried=0;S={}
for f in glob.glob('results/*.csv'):
  for l in open(f):
    x=l.strip().split(',')
    if x[0]=='B':B.setdefault((x[1],x[2]),{})[int(x[3])]=np.array(x[4:],float).reshape(2,6)
    if x[0]=='S':S[(x[1],x[2])]=l.strip()
    if x[0]=='E':tried+=int(x[2])
def st(s,n):
  a,b,aa,bb,ab,eq=np.moveaxis(s,-1,0)/n;c=n/(n-1)
  return a-b,((aa-a*a)-(bb-b*b))*c,((aa-a*a)+(bb-b*b)-2*(ab-a*b))*c, (aa-a*a+bb-b*b)*c/2,eq
ks=sorted(B);H1=np.array([sum(B[k][j] for j in range(4)) for k in ks]);H2=np.array([sum(B[k][j] for j in range(4,8)) for k in ks])
m1,v1,*_=st(H1,256);m2,v2,*_=st(H2,256)
o=np.argsort(-abs(v1[:,1]))[:64]
pk=[tuple(l.split(',')[1:3]) for l in open('real/boards.csv')]
print('kept',len(ks),'tried',tried,'pick same',[ks[i] for i in o]==pk,'lines same',[S[k] for k in pk]==[l.strip() for l in open('real/boards.csv')])
R={}
for f in glob.glob('real/[0-9]*.csv'):
  L=open(f).read().split('\n');assert 'E' in L
  for l in L:
    x=l.split(',')
    if len(x)>5:R.setdefault((x[0],x[1]),{})[int(x[2])]=np.array(x[4:],float).reshape(2,6)
print(len(R),{tuple(sorted(r)) for r in R.values()})
rep={}
for k,r in R.items():
  for j,a in r.items():rep.setdefault(a.tobytes(),[]).append((k,j))
print('dup rows',sum(len(v)>1 for v in rep.values()))
Z=np.array([sum(R[k].values()) for k in pk]);z=st(Z,60);ii=[ks.index(k) for k in pk];s=np.sign(v1[ii,1])
rng=np.random.default_rng(5);I=rng.integers(64,size=(10000,64))
def ci(n,f):
  t=np.array([f(i) for i in I]);print('%-46s %+.3f [%+.3f,%+.3f]'%(n,f(np.arange(64)),*np.percentile(t,[2.5,97.5])))
r=.54;th=np.log(2.9)
for k in(1,0):
  M=s*z[0][:,k];D=s*z[1][:,k];M0=s*m2[ii,k];D0=s*v2[ii,k];oth=s<0
  print('--',[20,10][1-k] if 0 else ('10','20')[k],'var',z[3][:,k].mean(),'eq',z[4][:,k].mean())
  ci('D',lambda i:D[i].mean());ci('D0',lambda i:D0[i].mean());ci('ratio',lambda i:D[i].mean()/D0[i].mean());ci('M',lambda i:M[i].mean())
  w1,w2=th/r,th**2/2/r**2;G=w1*M+w2*D
  ci('G',lambda i:G[i].mean());ci('G wider=favourite',lambda i:G[i][~oth[i]].mean());ci('G switched',lambda i:G[i][oth[i]].mean())
  g=184*64/tried
  print('w',w1,w2,'g',g,'switches per game',g*oth.mean(),oth.sum())
  ci('per game',lambda i:np.exp(g*(oth*G)[i].mean()));ci('mean part per game',lambda i:np.exp(g*(oth*w1*M)[i].mean()));ci('var part per game',lambda i:np.exp(g*(oth*w2*D)[i].mean()))
  for q in (2.1,2.7,3.2):
    t=np.log(q);print(q,np.exp(g*(oth*(t/r*M+t*t/2/r/r*D)).mean()))
  ci('M sw',lambda i:M[i][oth[i]].mean());ci('D sw',lambda i:D[i][oth[i]].mean())
  ci('M nosw',lambda i:M[i][~oth[i]].mean());ci('D nosw',lambda i:D[i][~oth[i]].mean())
  ci('D sw - D nosw',lambda i:D[i][oth[i]].mean()-D[i][~oth[i]].mean())
  ci('W16 M sw',lambda i:M0[i][oth[i]].mean());ci('W16 D sw',lambda i:D0[i][oth[i]].mean())
  ci('W16 per game',lambda i:np.exp(g*(oth*(w1*M0+w2*D0))[i].mean()))
  # unselected-by-favourite mean diff a-b
  ci('fav - second mean',lambda i:z[0][:,k][i].mean());ci('W16 fav-second',lambda i:m2[ii,k][i].mean())
  P=[np.array([st(sum(R[kk][j] for j in js),30)[1][k] for kk in pk])*s for js in((0,10,20),(30,40,50))]
  print('halves corr of D',np.corrcoef(*P)[0,1],[p.mean() for p in P],'cor',np.corrcoef(D,D0)[0,1])
  # per-round per game
  print('per round',[round(float(np.exp(g*(oth*(w1*s*st(np.array([R[kk][j] for kk in pk]),10)[0][:,k]+w2*s*st(np.array([R[kk][j] for kk in pk]),10)[1][:,k])).mean())),2) for j in range(0,60,10)])
  seeds=np.array([x[0] for x in pk]);u=np.unique(seeds);t=[]
  for _ in range(10000):
    i=np.concatenate([np.where(seeds==q)[0] for q in rng.choice(u,len(u))]);t.append((D[i].mean(),D[i].mean()/D0[i].mean(),G[i].mean(),np.exp(g*(oth*G)[i].mean())))
  print('cluster by seed D ratio G game',np.percentile(t,[2.5,97.5],axis=0).round(3).tolist(),len(u))
  # all 500 favourite-vs-second at width16
print('all 500 W16 fav-second mean 20',m2[:,1].mean(),'extreme share fav wider',(~oth).mean(),'all',(v1[:,1]>0).mean())
