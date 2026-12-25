import gzip,subprocess,collections,numpy as np
raw=gzip.decompress(subprocess.run(['git','-C','/home/user/digkiwi','show','1fbcf9be004b7103ff62af53b95074509bc6321d:research/hole_gap/data/pairs_p2.csv.gz'],capture_output=True).stdout).decode()
R=collections.defaultdict(dict)
for l in raw.split():
  v=l.split(',');
  if v[1]=='0':R[v[0]][int(v[2]),int(v[3])]=[float(x) for x in v[4:]]
P=[(a,b) for a in range(10) for b in range(10) if a!=b]
X=np.array([[a==i for i in range(10)]+[b==i for i in range(1,10)]+[abs(a-b)==1,abs(a-b)==2] for a,b in P],float);W=np.linalg.pinv(X)[19]
B=list(R);A=np.array([[R[b][p] for p in P] for b in B])
print(len(B),'last col',A[:,:,2].mean(),A[:,:,5].mean())
adj=np.array([abs(a-b)==1 for a,b in P]);far=np.array([abs(a-b)>=3 for a,b in P])
print('cap adj/far',A[:,adj,2].mean(),A[:,far,2].mean())
e=A[:,:,:3].sum(2)@W;cap=A[:,:,2].mean(1)
print('d1<0 boards',(e<0).sum(),'by cap');o=np.argsort(cap)
for i in o[:15]:print(B[i],cap[i].round(3),e[i].round(3))
# rigorous: adjacent exact (no cap) and below every same-first-hole far pair lower bound
n=0;bb=0
for i in range(len(B)):
  D={p:A[i,j] for j,p in enumerate(P)};S=0
  for a,b in P:
    if abs(a-b)==1 and D[a,b][2]==0:
      # vs far pairs sharing first and sharing second
      if all(D[a,b][:3].sum()<D[a,c][:3].sum() for c in range(10) if abs(a-c)>=3) and all(D[a,b][:3].sum()<D[c,b][:3].sum() for c in range(10) if abs(b-c)>=3): S+=1
  n+=S;bb+=S>0
print('rigorous adj cheaper than all far sharing a hole:',n,'pairs on',bb,'boards')
