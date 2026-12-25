import csv,subprocess,numpy as np,collections
rng=np.random.default_rng(5);B=5000
r=lambda x:[int(v) for v in x.split(',')]
g='/home/user/digkiwi'
fs=subprocess.check_output(['git','-C',g,'ls-tree','-r','--name-only','a58a3682','research/luck/results/cross/'],text=True).split()
o=[]
for f in fs:
    for l in subprocess.check_output(['git','-C',g,'show','a58a3682:'+f],text=True).splitlines(): o.append(r(l)[1:])
o=np.array(o,float).reshape(-1,2,2);ok=(o<900).all((1,2));O=o[ok]
# per-block unbiased pieces: E(half squared diffs)
def comp(y): # y n,2,2 -> between-share numerators by covariance, total var. order rows=p? see labels
    m=y.mean();d=y-m
    return np.stack([(d[:,0,0]*d[:,0,1]+d[:,1,0]*d[:,1,1])/2,(d[:,0,0]*d[:,1,0]+d[:,0,1]*d[:,1,1])/2,(d**2).mean((1,2))],1)
c=comp(O);i=rng.integers(0,len(c),(B,len(c)))
s=np.array([c[j].mean(0) for j in i]);hp=(s[:,0]+s[:,1])/s[:,2]
q=lambda x:np.percentile(x,[2.5,97.5]).round(4)*100
print('orig blocks',len(o),len(O),'axes',c.mean(0)[:2]/c.mean(0)[2]*100,'H+P',(c[:,0]+c[:,1]).mean()/c[:,2].mean()*100,q(hp),'totvar',c[:,2].mean())
D=collections.defaultdict(dict)
for x in csv.DictReader(open('/home/user/rv-audit-foundations/research/audit_foundations/findings/97/games.csv')):
    D[(x['batch'],x['block'])][(x['dice'],int(x['cell'][1]),int(x['cell'][3]))]=float(x['pieces'])
ds=sorted({k[0] for v in D.values() for k in v}-{'original'})
Y=np.array([[[[v[(d,a,b)] for b in(0,1)] for a in(0,1)] for d in ds] for v in D.values()]);Y=Y[(Y<900).all((1,2,3))]
d=Y-Y.mean((0,2,3),keepdims=True);n=4
def cr(U,W): # mean over dice pairs d!=d'
    return ((U.sum(1)*W.sum(1)-(U*W).sum(1))/(n*(n-1)))
tot=(d**2).mean((1,2,3));R=cr(d,d).mean((1,2))
sameA=((d[:,:,0,0]*d[:,:,0,1]+d[:,:,1,0]*d[:,:,1,1])/2).mean(1);sameB=((d[:,:,0,0]*d[:,:,1,0]+d[:,:,0,1]*d[:,:,1,1])/2).mean(1)
crA=(cr(d[:,:,0,0],d[:,:,0,1])+cr(d[:,:,1,0],d[:,:,1,1]))/2;crB=(cr(d[:,:,0,0],d[:,:,1,0])+cr(d[:,:,0,1],d[:,:,1,1]))/2
K=np.stack([R,sameA+sameB,crA+crB,tot],1);k=K.mean(0);print('80blk R, same-dice H+P, cross-dice H+P',k[:3]/k[3]*100)
i=rng.integers(0,len(K),(B,len(K)));b=K[i].mean(1);b=b[:,:3]/b[:,3:]
print('R',q(b[:,0]),'cross H+P',q(b[:,2]),'pair own cross',(k[0]-k[2])/k[3]*100,q(b[:,0]-b[:,2]),'pair own same',(k[0]-k[1])/k[3]*100,q(b[:,0]-b[:,1]))
print('pair w/4000',k[0]/k[3]*100-(c[:,0]+c[:,1]).mean()/c[:,2].mean()*100,q(b[:,0]-hp))
