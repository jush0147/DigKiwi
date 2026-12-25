import gzip,numpy as np,glob
D='/tmp/claude-0/s/041741265600/scratchpad/review/r4';G='/home/user/rv-adaptive-worlds/research/adaptive_worlds/games'
rd=lambda f:[(l.split(',')[0],[float(v) for v in l.strip().split(',')[1:]]) for l in open(f)]
seeds=open(D+'/seeds.txt').read().split(); new=rd(G+'/luck.csv'); old=dict(x for f in glob.glob(D+'/pub/*') for x in rd(f))
print('prefix',[k for k,_ in new]==seeds[:len(new)])
a=np.array([v for _,v in new]);b=np.array([old[k] for k,_ in new]);n=len(a)
L=lambda x:np.c_[x[:,3::2].sum(1),x[:,4::2].sum(1)]
print('cols',a.shape,b.shape,'skipped mean',a[:,2].mean(),b[:,2].mean(),'zero col',a[:,1].max(),b[:,1].max())
for nm,x in(('new',L(a)),('old',L(b)),('diff',L(a)-L(b))): print(nm,x.mean(0),x.std(0,ddof=1)/n**.5)
A=np.array([old[k] for k in seeds if k in old]);w=np.linalg.lstsq(L(A)-L(A).mean(0),A[:,0]-A[:,0].mean(),rcond=None)[0]
rest=np.array([old[k] for k in seeds[n:]]);w2=np.linalg.lstsq(L(rest)-L(rest).mean(0),rest[:,0]-rest[:,0].mean(),rcond=None)[0]
for ww in(w,w2):
  d=a[:,0]-b[:,0]-(L(a)-L(b))@ww;print('coef',ww,'gap',d.mean(),'se',d.std(ddof=1)/n**.5)
d0=d; print('blocks',[round(float(q.mean()),2) for q in np.array_split(d0,5)])
r=a[:,0]-b[:,0];print('raw W/T/L',(r<0).sum(),(r==0).sum(),(r>0).sum(),'corr',np.corrcoef(a[:,0],b[:,0])[0,1])
m=[l.split('|')[0].split(',') for l in gzip.open(G+'/moves.gz','rt')];M={x[0]:x for x in m}
print('moves',len(m),'locks agree',all(float(M[k][1])==v[0] for k,v in new if k in M),'headers',m[:3],'avg col3',np.mean([float(x[2]) for x in m]), 'avg col4',np.mean([float(x[3]) for x in m]))
