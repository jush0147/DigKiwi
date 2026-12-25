import glob,itertools,numpy as np
W='w144/research/variance/'
old={};tried=0
for f in glob.glob(W+'results/*.csv'):
    for l in open(f):
        x=l.strip().split(',')
        if x[0]=='B': old.setdefault((x[1],x[2]),{})[int(x[3])]=np.array(x[4:],float).reshape(2,6)
        if x[0]=='E': tried+=int(x[2])
pk=[tuple(l.split(',')[1:3]) for l in open(W+'real/boards.csv')]
new={}
for f in glob.glob(W+'real/[0-9]*.csv'):
    for l in open(f):
        x=l.strip().split(',')
        if len(x)>5: new.setdefault((x[0],x[1]),{})[int(x[2])//10]=np.array(x[4:],float).reshape(2,6)
def dm(s,n,k): return (s[...,k,0]-s[...,k,1])/n
def dv(s,n,k):
    a,b,aa,bb=[s[...,k,j] for j in range(4)]
    return ((aa-a*a/n)-(bb-b*b/n))/(n-1)
O=np.array([[old[p][j] for j in range(8)] for p in pk]);N=np.array([[new[p][j] for j in range(6)] for p in pk])
s=np.sign(dv(O[:,:4].sum(1),256,1)); sw=s<0; g=184*64/tried
rng=np.random.default_rng(11);I=rng.integers(64,size=(10000,64))
def ci(name,f):
    print(f'{name:45s} {f(np.arange(64)):.3f} [%.3f, %.3f]'%tuple(np.nanpercentile([f(i) for i in I],[2.5,97.5])))
print('g',g,'switched',sw.sum(),g*sw.mean(),'allties/game',184*len(old)/tried)
th=np.log(2.9);w1=th/.54;w2=w1*w1/2
for k in (1,0):
    print('--- locks',(10,20)[k]); M=s*dm(N.sum(1),60,k);D=s*dv(N.sum(1),60,k);D0=s*dv(O[:,4:].sum(1),256,k)
    G=w1*M+w2*D
    ci('per game',lambda i:np.exp(g*(sw*G)[i].mean()))
    ci('mean only',lambda i:np.exp(g*(sw*w1*M)[i].mean())); ci('spread only',lambda i:np.exp(g*(sw*w2*D)[i].mean()))
    ci('per switched decision',lambda i:np.exp(G[i][sw[i]].mean()))
    ci('switched mean',lambda i:M[i][sw[i]].mean());ci('switched var',lambda i:D[i][sw[i]].mean())
    ci('nonswitched var',lambda i:D[i][~sw[i]].mean())
    ci('signed ratio',lambda i:D[i].mean()/D0[i].mean())
    sp=[(c,[j for j in range(6) if j not in c]) for c in itertools.combinations(range(6),3) if 0 in c]
    pr=np.mean([dv(N[:,list(c)].sum(1),30,k)*dv(N[:,d].sum(1),30,k) for c,d in sp],0)
    sq=[((4,5),(6,7)),((4,6),(5,7)),((4,7),(5,6))]
    qr=np.mean([dv(O[:,list(c)].sum(1),128,k)*dv(O[:,list(d)].sum(1),128,k) for c,d in sq],0)
    ci('V2 RMS spread diff',lambda i:np.sqrt(max(pr[i].mean(),0)));ci('W16 RMS',lambda i:np.sqrt(max(qr[i].mean(),0)))
    ci('RMS ratio',lambda i:np.sqrt(max(pr[i].mean(),0)/qr[i].mean()))
    ci('RMS^2 minus signed^2 (V2)',lambda i:pr[i].mean()-D[i].mean()**2)
    print('P(boot per game>=1)',np.mean([(sw*G)[i].mean()>=0 for i in I]))
print('--- favourite minus second, 20 locks'); F=dm(N.sum(1),60,1)
ci('all 64',lambda i:F[i].mean());ci('favourite wilder boards',lambda i:F[i][~sw[i]].mean())
