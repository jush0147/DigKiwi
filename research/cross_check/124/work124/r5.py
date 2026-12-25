import numpy as np,os
D='/home/user/digkiwi';import subprocess
def pub(i): return {l.split(',')[0]:l.split(',')[1:] for l in subprocess.run(['git','-C',D,'show',f'1fbcf9be:research/hole_gap/data/game{i}.csv'],capture_output=True,text=True).stdout.split()}
G=[pub(i) for i in range(5)]
def go(K,cols):
  H=np.array([[int(c) for c in G[0][k][2]] for k in K]);d=abs(np.diff(H))
  X=np.column_stack([np.ones(len(K)),(d==1).sum(1),(d==2).sum(1),(H[:,2:]==H[:,:-2]).sum(1)])
  Y=np.array([[c[k] for c in cols] for k in K],float);XI=np.linalg.inv(X.T@X);b=XI@X.T@Y;h=np.einsum('ij,jk,ik->i',X,XI,X)
  r=(Y-X@b)/(1-h)[:,None];se=lambda e:np.sqrt((XI@(X.T*e**2)@X@XI)[1,1])
  for j in range(Y.shape[1]): print(f'   mean {Y[:,j].mean():.2f} d1 {b[1,j]:+.3f} +-{1.96*se(r[:,j]):.3f}; real minus {b[1,0]-b[1,j]:+.3f} +-{1.96*se(r[:,0]-r[:,j]):.3f}; paired mean diff {(Y[:,j]-Y[:,0]).mean():+.2f} +-{1.96*(Y[:,j]-Y[:,0]).std()/len(K)**.5:.2f}')
g=[{k:float(v[1]) for k,v in x.items()} for x in G]
for m in(5,6,7):
  if os.path.exists(f'r{m}.csv'):
    c={l.split(',')[0]:float(l.split(',')[2]) for l in open(f'r{m}.csv') if l.endswith('\n')}
    K=sorted(c);print('rule',m,len(K),'games; order real, moved(4), mine');go(K,[g[0],g[4],c])
if os.path.exists('r0.csv'):
  L=[l for l in open('r0.csv') if l.endswith('\n')];n=np.array([eval(l.split(',',3)[3]) for l in L]);print('rule0 same locks',sum(float(l.split(',')[2])==g[0][l.split(',')[0]] for l in L),len(L));print(n.mean(0))
