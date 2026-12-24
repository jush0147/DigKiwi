import subprocess as sp, json, numpy as np
from scipy.stats import beta, spearmanr
R='/home/user/digkiwi'
def sh(*a): return sp.run(['git','-C',R,*a],capture_output=True,text=True,check=True).stdout
def show(c,p): return sh('show',f'{c}:{p}')
def ls(c,p): return sh('ls-tree','-r','--name-only',c,p).split()
B='research/batch/results'
def rows(c,files,col=1):
    d={}
    for f in files:
        for l in show(c,f).splitlines():
            x=l.split(',')
            if x[0].isdigit():
                assert x[0] not in d; d[x[0]]=float(x[col])
    return d
fs=ls('c92eeb5f',B)
D={f'atlas{n}':rows('c92eeb5f',[f for f in fs if '/fewest-' in f and f.endswith(f'/fewest-{n}.csv')]) for n in (100000,300000,1000000)}
D|={f'beam{w}':rows('c92eeb5f',[f for f in fs if '/known-' in f and f.endswith(f'/beam-{w}.csv')]) for w in (600,6000,60000,240000)}
seeds=show('c9a1277','research/atlas/seeds.txt').split()
neon={}
for l in show('d30fa91420d0','research/info_horizon/results.jsonl').splitlines():
    x=json.loads(l); neon.setdefault(x['arm'],{})[str(x['seed'])]=x['pieces']
print('seeds',len(seeds),len(set(seeds)),'same as #115 file',sorted(seeds)==sorted(show('f579f2d0','research/info_horizon/blind_seeds_128.txt').split()))
for k,v in D.items(): assert set(v)==set(seeds),(k,len(v))
g=lambda d:np.array([d[s] for s in seeds],float)
A={k:g(v) for k,v in D.items()}; L=g(neon['legal'])
rng=np.random.default_rng(7); I=rng.integers(0,128,(20000,128))
def cor(a,b,I=I):
    x,y=a[I],b[I]; x=x-x.mean(1,keepdims=True); y=y-y.mean(1,keepdims=True)
    c=(x*y).sum(1)/np.sqrt((x**2).sum(1)*(y**2).sum(1)); return '%.3f [%.2f, %.2f]'%(np.corrcoef(a,b)[0,1],*np.percentile(c,(2.5,97.5)))
def line(k,v):
    n=(v<=157).sum(); print(f'{k:13} mean {v.mean():.2f} [{np.percentile(v[I].mean(1),2.5):.2f}, {np.percentile(v[I].mean(1),97.5):.2f}] sd {v.std(ddof=1):.2f} {v.min():.0f}-{v.max():.0f} <=155 {(v<=155).sum()} <=156 {(v<=156).sum()} <=157 {n} <=165 {(v<=165).sum()} r legal {cor(v,L)}')
line('legal',L)
for k,v in A.items(): line(k,v)
print('CP 5/128',beta.ppf(.025,5,124),beta.ppf(.975,6,123))
W=[A[f'beam{w}'] for w in (600,6000,60000,240000)]; best=W[-1]
print('atlas below widest beam:',{k:int((A[k]<best).sum()) for k in A if k[0]=='a'})
for a,b,n in zip(W,W[1:],('600>6k','6k>60k','60k>240k')):
    d=a-b; m=d[I].mean(1); print(n,'drop %.2f [%.2f, %.2f]'%(d.mean(),*np.percentile(m,(2.5,97.5))),'seeds better/same/worse',(d>0).sum(),(d==0).sum(),(d<0).sum(),'per doubling %.3f'%(d.mean()/np.log2(10 if n[0]=='6' and n!='60k>240k' else 4)))
# same-seed agreement between legal players
k6=rows('554d63b4',[f for f in ls('554d63b4',B) if '/glimpse-k6-' in f and f.endswith('games.csv')]); K=g(k6)
print('#120 legal mean %.2f'%K.mean(),'r with #115 legal',cor(K,L),' r with omniscient',cor(K,best))
print('omniscient with mean of the two legal',cor((K+L)/2,best))
print('omniscient vs mean of all five #115 arms',cor(sum(g(v) for v in neon.values())/len(neon),best))
print('#115 arms with legal',{a:round(np.corrcoef(g(v),L)[0,1],2) for a,v in neon.items()})
F=ls('58e545d0','research/dense_leaf/results'); import re
G={}
for a in ('dense','narrow','plain'):
    ff=[f for f in F if re.search(rf'/{a}-\d+\.csv$',f)]
    if ff: G[a]=rows('58e545d0',ff)
print('3000-seed arms',{a:len(v) for a,v in G.items()})
if len(G)>1:
    s=sorted(set.intersection(*[set(v) for v in G.values()])); X={a:np.array([v[i] for i in s]) for a,v in G.items()}
    J=rng.integers(0,len(s),(2000,len(s)))
    M=np.array(list(X.values())); C=np.cov(M); n=len(M); off=(C.sum()-np.trace(C))/(n*(n-1)); sb=off; tot=np.trace(C)/n
    print('seeds',len(s),{(a,b):cor(X[a],X[b],J) for a in X for b in X if a<b},'common share of variance %.2f, sd of seed part %.2f'%(sb/tot,sb**.5))
    for a in X:
        for b in X:
            if a<b:
                p,q=X[a]<=np.percentile(X[a],5),X[b]<=np.percentile(X[b],5); print(a,b,'both best 5%%: %d, chance %.1f'%((p&q).sum(),p.sum()*q.sum()/len(s)))
# legal extremes against the omniscient minimum
o=np.argsort(L); print('omniscient mean, best 32 legal %.2f, worst 32 %.2f'%(best[o[:32]].mean(),best[o[-32:]].mean()))
z=best<=157; print('legal on the seeds with omniscient <=157',L[z],'mean %.2f vs rest %.2f'%(L[z].mean(),L[~z].mean()),'#120 legal',K[z])
# cross
c=np.array([[int(v) for v in l.split(',')] for l in show('c9a1277','research/atlas/results/cross.csv').splitlines()[1:]])
P,H=np.unique(c[:,0]),np.unique(c[:,1]); m=np.zeros((14,14)); m[np.searchsorted(P,c[:,0]),np.searchsorted(H,c[:,1])]=c[:,2]
def parts(m):
    gm=m.mean(); r=m.mean(1)-gm; h=m.mean(0)-gm; e=m-gm-r[:,None]-h; me=(e**2).sum()/169; return (14*(r**2).sum()/13-me)/14,(14*(h**2).sum()/13-me)/14,me
p,h,e=parts(m); t=p+h+e; print('cross mean %.2f min %d pieces %.2f %.0f%% holes %.2f %.0f%% rest %.2f %.0f%%'%(m.mean(),m.min(),p,100*p/t,h,100*h/t,e,100*e/t))
# reruns by this audit: search really ordered by cel4 (see report), against the recorded searches
import os
def load(f): return {l.split(',')[0]:float(l.split(',')[1]) for l in open(f) if l.count(',')==4} if os.path.exists(f) else {}
for f,w in (('c600.csv','beam600'),('c6000.csv','beam6000')):
    d=load(f); s=[x for x in seeds if x in d]; a=np.array([d[x] for x in s])
    if len(s):
        b={k:np.array([D[k][x] for x in s]) for k in ('beam600','beam6000','beam60000','beam240000')}
        print(f,len(s),'cel4 order mean %.2f'%a.mean(),{k:round(v.mean(),2) for k,v in b.items()},'against',w,'better/same/worse',(a<b[w]).sum(),(a==b[w]).sum(),(a>b[w]).sum(),'mean of the lower of the two %.2f'%np.minimum(a,b[w]).mean(),'below widest on',[(x,int(p),int(q)) for x,p,q in zip(s,a,b['beam240000']) if p<q])
for f in ('o_dedup.csv','o_dedup200.csv','o_dense.csv','o_small.csv'):
    d=load(f); print(f,len(d),'all equal to recorded beam_6000',all(d[x]==D['beam6000'][x] for x in d))
