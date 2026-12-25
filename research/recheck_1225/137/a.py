import gzip,glob,numpy as np
B='w137/research/beam_loss/'; rng=np.random.default_rng(1)
seeds=[l.strip() for l in open(B+'seeds.txt')]
S={};W={};
for s in seeds:
    for l in gzip.open(B+f'results/{s}.csv.gz','rt'):
        x=l.strip().split(',')
        if x[0]=='S':S[s,int(x[2])]=x
        elif x[0]=='W':W.setdefault((s,int(x[2])),[]).append((int(x[4]),int(x[5]),int(x[6]),int(x[3]),x[7]))
K=list(S);n=len(K);print(n,sum(map(len,W.values())),set(map(len,W.values())))
seed=np.array([seeds.index(k[0]) for k in K])
g=np.array([[w[0] for w in W[k]] for k in K]);f=np.array([[w[1] for w in W[k]] for k in K])
print('gain<0',(g<0).sum(),'lost',(g>0).mean(),'any',(g>0).any(1).mean())
for t in (1,2,5,10,20,50,100,200):print('gain>=%d milli'%t,round((g>=t).mean(),4),end='; ')
print();v=g[g>0];print('values top',np.unique(v,return_counts=True)[0][:10],np.percentile(v,[5,10,25,50,75]))
L=(g>0).mean(1)
ps=[L[seed==i].mean() for i in range(8)];print('per seed',np.round(ps,4),'cluster t se',np.std(ps,ddof=1)/8**.5)
d=f[g>0];print('lock',{i:round((d==i).mean(),3) for i in range(1,10)})
ch=np.array([S[k][9]!='-' for k in K]);print('changed',ch.sum(),ch.mean(),'per seed',[ch[seed==i].sum() for i in range(8)])
hand=np.array([[w[2] for w in W[k]] for k in K]);print('handed',hand[g>0].mean())
print('changed but no loss',(ch&(L==0)).sum(), 'loss in changed',L[ch].mean(),L[~ch].mean())
a=np.zeros(n);h=np.zeros((n,2));vr=np.zeros(n)
for i,k in enumerate(K):
    if ch[i]:
        x=list(map(float,S[k][9:13]));a[i]=(x[0]+x[2])/512;h[i]=x[0]/256,x[2]/256
        vr[i]=((x[1]+x[3])-512*a[i]**2)/511
def load(d):
    r={}
    for p in glob.glob(B+d+'/*.csv'):
        for l in open(p):
            x=l.strip().split(',')
            if x[0]!='E':r[x[0],int(x[1]),int(x[3])]=float(x[4]);assert x[2]==S[x[0],int(x[1])][5]
    return r
A=load('again');M=load('more')
c=184/.54
V={'n16':a}
for nme,src,w in(('n64',A,0),('st8',A,1),('st24',M,1)):
    V[nme]=np.array([src.get((*k,w),np.nan) if ch[i] else 0. for i,k in enumerate(K)]);assert not np.isnan(V[nme]).any()
V['st32']=(8*V['st8']+24*V['st24'])/32
idx=np.where(ch)[0]
sb=[np.where(seed==i)[0] for i in range(8)]
for nme,v in V.items():
    m=v[ch].mean();se=v[ch].std(ddof=1)/97**.5
    b1=v[ch][rng.integers(0,97,(20000,97))].mean(1)*97/n*c
    b2=np.array([v[np.concatenate([q[rng.integers(300,size=300)] for q in sb])].mean() for _ in range(4000)])*c
    sm=np.array([v[q].mean() for q in sb])*c; 
    print(nme,'rows %.4f se %.4f'%(m,se),'pieces %.3f'%(v.mean()*c),'fixedfreq',np.round(np.percentile(b1,[2.5,97.5]),2),'all boards',np.round(np.percentile(b2,[2.5,97.5]),2),'seed t7 +-%.2f'%(2.365*sm.std(ddof=1)/8**.5),np.round(sm,2),'zero',(v[ch]==0).sum())
X=np.array([V[k][ch] for k in('n16','n64','st8','st24','st32')]);print(np.round(np.corrcoef(X),3))
print('sd',X.std(1,ddof=1),'noise per future n16 sd',np.sqrt(vr[ch].mean()))
# covariances: noise-free signal
C=np.cov(X);sig=C[2,3];print('stock signal var (cov of 8,24)',sig,'var24',C[3,3],'rel24',sig/C[3,3],'n16 noise var',vr[ch].mean()/512,'rel',1-vr[ch].mean()/512/C[0,0])
nv=(C[2,2]-C[3,3])/(1/8-1/24);print('noise/future from var diff',nv,'signal',C[3,3]-nv/24, 'C',C[2,2],C[3,3])
D=X[3]-X[0];D32=X[4]-X[0]
for nm,D in(('st24-n16',X[3]-X[0]),('st32-n16',X[4]-X[0]),('n64-n16',X[1]-X[0]),('st24-n64',X[3]-X[1])):
    print(nm,D.mean(),D.std(ddof=1)/97**.5,'t',D.mean()/(D.std(ddof=1)/97**.5))
r=np.array([[np.corrcoef(X[i][q],X[j][q])[0,1] for i,j in((0,3),(0,4),(2,3))] for q in rng.integers(0,97,(5000,97))]);print('corr CIs',np.percentile(r,[2.5,97.5],axis=0).T)
E=[]
for q in rng.integers(0,97,(5000,97)):
    c2=np.cov(X[:,q]);s=c2[2,3]
    E.append((c2[0,4]/np.sqrt(max(s,1e-9)*c2[0,0])))
c0=(C[0,4])/np.sqrt(sig*C[0,0]);print('disattenuated r n16 vs stock',c0,'n16-st24 form',C[0,3]/np.sqrt(sig*C[0,0]),np.percentile(E,[2.5,50,97.5]))
sg=np.sign(X);print('sign agreement n16/st24',(sg[0]==sg[3]).mean(),'n16 pos',(X[0]>0).mean(),'st24 pos',(X[3]>0).mean())
o=np.argsort(X[0]);print('worst 5 n16',X[0][o[:6]],'st24',X[3][o[:6]])
print('=====');zz=X==0;print('zeros overlap n16/st24',(zz[0]&zz[3]).sum(),(zz[0]&zz[1]).sum(),(zz[0]&zz[2]).sum())
# expected corr n16-st24 if true agreement were perfect
for r in(sig,nv and C[3,3]-nv/24):print('ceiling corr',np.sqrt(min(1,r/C[3,3])*.96))
# futures noise share, change-of-first-lock spacing/autocorr
v=V['st24'];print('lag1 of won24 in changed adj',[ (k,) for k in []])
z=(L-np.array([ps[i] for i in seed]));print('lag1 autocorr lost share',np.mean([np.corrcoef(L[q][:-1],L[q][1:])[0,1] for q in sb]))
print('boot lost',np.percentile([L[rng.integers(0,n,n)].mean() for _ in range(4000)],[2.5,97.5]))
gb=np.array([len(S[k][8].split()) for k in K]);print('garb r',np.corrcoef(gb,L)[0,1])
from math import erf
s=X[3].std(ddof=1)/97**.5;print('P(sign neg) st24 z',X[3].mean()/s,'st32 z',X[4].mean()/(X[4].std(ddof=1)/97**.5))
# rows for noise only: how much of st24 se is within-board futures
print('se total',s,'futures part',np.sqrt((C[3,3]-sig)/97),'boards part',np.sqrt(sig/97))
