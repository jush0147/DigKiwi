"""Do the mistaken boards have holes or pieces in common? Chosen after seeing the results. Usage: python3 miss.py, in this folder"""
import glob, numpy as np
R='results/'; B=[]
for f in glob.glob(R+'autopsy-*.csv'):
    for l in open(f):
        x=l.strip().split(',')
        if x[1]=='end': continue
        g=[list(map(float,y.split(':'))) for y in x[8].split()]; p=list(map(int,x[7].split()))
        B.append((x[0],int(x[1]),float(x[2]),int(x[3],16),list(map(int,x[4].split())),int(x[5]),list(map(int,x[6].split())),p,g))
n=len(B); print(n,'boards'); N='IOTSZJL'
rng=np.random.default_rng(0)
# holes: the stationary chain, edge columns half as likely, never twice the same
w=np.ones(10); w[[0,9]]=.5; P=np.tile(w,(10,1)); np.fill_diagonal(P,0); P/=P.sum(1,keepdims=True); s=np.ones(10)/10
for _ in range(200): s=s@P
def th(f):  # expectation of a function of the first two or three holes
    return sum(s[a]*P[a,b]*P[b,c]*f(a,b,c) for a in range(10) for b in range(10) for c in range(10))
H=np.array([b[6][:3] for b in B]); se=lambda p:(p*(1-p)/n)**.5
def row(name,x,t): m=np.mean(x); print(f'{name:44s} {m:6.1%}  expected {t:6.1%}  z {(m-t)/se(t):+.1f}')
for k in range(1,10): row(f'distance to the second hole {k}',abs(H[:,0]-H[:,1])==k,th(lambda a,b,c:abs(a-b)==k))
row('third hole over the first',H[:,0]==H[:,2],th(lambda a,b,c:a==c)); row('first hole at the edge',(H[:,0]%9)==0,s[0]+s[9]); row('second hole at the edge',(H[:,1]%9)==0,s[0]+s[9])
for k in range(1,10): row(f'distance second to third {k}',abs(H[:,1]-H[:,2])==k,th(lambda a,b,c:abs(c-b)==k))
Q=np.array([b[4] for b in B]); print('Hold      ',{N[i]:round(np.mean(Q[:,0]==i),3) for i in range(7)}); print('Current   ',{N[i]:round(np.mean(Q[:,1]==i),3) for i in range(7)},'expected .143, error .012')
print('Next      ',{N[i]:round(np.mean(Q[:,2]==i),3) for i in range(7)})
v=np.array([len(b[6]) for b in B]); print('rows seen',np.bincount(v)[3:]/n)
c=np.array([bin(b[3]).count('1') for b in B]); print('blocks above the garbage: mean',c.mean(),np.percentile(c,[10,50,90]))
def block(b):  # is the first hole covered
    return any(b[3]>>(10*y+b[6][0])&1 for y in range(6))
print('first hole covered',np.mean([block(b) for b in B]))
gain=np.array([b[8][b[7][1]][1] for b in B]); print('mean gain of the rollout choice',gain.mean().round(4))
