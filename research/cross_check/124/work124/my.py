import numpy as np,gzip,collections
D='/x/'
G=[{l.split(',')[0]:l.strip().split(',')[1:] for l in open(D+f'game{i}.csv')} for i in range(5)]
K=sorted(G[0]); assert all(set(g)==set(K) and all(g[k][0]==G[0][k][0] and g[k][2]==G[0][k][2] for k in K) for g in G)
H=np.array([[int(c) for c in G[0][k][2]] for k in K]);Y=np.array([[float(g[k][1]) for g in G] for k in K])
print(len(K),len(set(map(tuple,H))),'holes len',H.shape,'max',Y.max(0))
d=abs(np.diff(H));print('dist counts/game',[(d==i).sum(1).mean().round(2) for i in range(10)])
def fit(X):
  XI=np.linalg.inv(X.T@X);b=XI@X.T@Y;r=Y-X@b
  # HC3 sandwich
  h=np.einsum('ij,jk,ik->i',X,XI,X)
  def se(e):
    e=e/(1-h);return np.sqrt((XI@(X.T*(e**2))@X@XI)[1,1])
  return b,r,se
one=np.ones(len(K));aba=(H[:,2:]==H[:,:-2]).sum(1)
cols=np.array([(H==c).sum(1) for c in range(1,10)]).T
base=np.column_stack([one,(d==1).sum(1),(d==2).sum(1),aba])
for tag,X in(('theirs',base),('+hole column counts',np.column_stack([base,cols]))):
  b,r,se=fit(X);print(tag)
  for m,n in enumerate(['real','del','placebo','unwall','moved']):
    s=se(r[:,m]);t=b[1,0]-b[1,m];st=se(r[:,0]-r[:,m])
    print(f'  {n:8} mean {Y[:,m].mean():.2f} int {b[0,m]:.1f} d1 {b[1,m]:+.3f} [{b[1,m]-1.96*s:+.3f},{b[1,m]+1.96*s:+.3f}] real-this {t:+.3f} [{t-1.96*st:+.3f},{t+1.96*st:+.3f}] share {t/b[1,0]:.0%} d2 {b[2,m]:+.3f}',f'aba {b[3,m]:+.3f}' if X.shape[1]>3 else '')
print('mean paired diff vs real',(Y-Y[:,:1]).mean(0),(Y-Y[:,:1]).std(0)/len(K)**.5)
# pairs
R=collections.defaultdict(dict)
for l in gzip.open(D+'pairs_p2.csv.gz','rt'):
  v=l.strip().split(',');R[v[0],int(v[1])][int(v[2]),int(v[3])]=[float(x) for x in v[4:]]
B=sorted({k[0] for k in R});P=[(a,b) for a in range(10) for b in range(10) if a!=b]
X=np.array([[a==i for i in range(10)]+[b==i for i in range(1,10)]+[abs(a-b)==1,abs(a-b)==2] for a,b in P],float)
print(len(B),'boards',{len(v) for v in R.values()})
for bag in(0,1):
  for m in range(4):
    y=np.array([[sum(R[k,m][p][bag*3:bag*3+3]) for p in P] for k in B]).T
    c=np.linalg.lstsq(X,y,rcond=None)[0][19];s=c.std(ddof=1)/len(B)**.5
    print(bag,m,f'{y.mean():.3f} d1 {c.mean():+.4f} [{c.mean()-2*s:+.4f},{c.mean()+2*s:+.4f}]')
