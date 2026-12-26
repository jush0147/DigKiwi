"""common.py   One set of duels for every way to tell the two choices apart."""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
A={}
for l in gzip.open('/home/user/digkiwi-arena/research/arena/opus/duels-1.csv.gz','rt'):
    v=l.strip().split(',')
    if len(v)==52: A[v[0],v[1]]=[float(v[-2]),float(v[-1])]
T=np.loadtxt('ends-back.csv',delimiter=','); K=[l.strip().split(',') for l in open('ends-key2.csv')]; G={}
for i,k in enumerate(K): G.setdefault((k[0],k[1]),([],[]))[int(k[2])].append(i)
G={k:v for k,v in G.items() if v[0] and v[1]}; said=np.array([float(k[3]) for k in K])
e=(T[:,:6]-T[:,6:]); print('noise^2 of a near-exact board value, by reveals:',np.round((e**2).mean(0)/4,4))
names=open('judges.names').read().split(); J={}
for l in open('judges.csv'):
    v=l.strip().split(',')
    if len(v)==3+len(names): J[v[0],v[1]]=[float(x) for x in v[3:]]
C={}
for l in open('calm.csv'):
    v=l.strip().split(',')
    if len(v)==19: C[v[0],v[1]]=[float(x) for x in v[3:]]
def table(keys,calm):
    h=np.array([A[k] for k in keys]); g=h.mean(1); c=np.mean(h[:,0]*h[:,1]); n=len(keys); D={}
    for i,x in enumerate(names):
        if x in('16:0','64:0','16:48','64:32','256:48'): D[x]=np.array([J[k][i] for k in keys])
    for j in (0,2,5):
        v=said+(T[:,j]+T[:,6+j])/2; D[f'16:0 ends, {j+1} reveals']=np.array([v[G[k][0]].min()-v[G[k][1]].min() for k in keys])
    D['16:0 ends, network']=np.array([said[G[k][0]].min()-said[G[k][1]].min() for k in keys])
    if calm:
        for j in (0,1,3,5): D[f'8 futures, {j} more']=np.array([(C[k][j]+C[k][8+j])/2 for k in keys])
    rng=np.random.default_rng(3); I=rng.integers(0,n,(2000,n)); print(n,'duels, knowing the truth wins %.4f'%np.maximum(g,0).mean(),'(too high: noise)')
    win={k:np.where(d<0,g,0) for k,d in D.items()}; ref=win['64:32']
    for k,d in D.items():
        b=-(d*g).sum()/(d*d).sum(); left=np.mean((-b*d-h[:,0])*(-b*d-h[:,1])); m=win[k][I].mean(1); q=(win[k]-ref)[I].mean(1)
        print(f'  {k:24} explains {1-left/c:.3f}, paid {b:.2f}, wins {win[k].mean():+.4f} [{np.percentile(m,2.5):+.4f}, {np.percentile(m,97.5):+.4f}], over 64:32 {(win[k]-ref).mean():+.4f} [{np.percentile(q,2.5):+.4f}, {np.percentile(q,97.5):+.4f}]')
sees=lambda k: k in G and k in J and k in A and not np.isnan(J[k]).any()
S=[k for k in A if sees(k)]; print(len(G),len(J),len(C),'common',len(S)); 
if len(S)>100: table(S,False)
S=[k for k in S if k in C]
if len(S)>100: table(S,True)
