"""獨立重算 #103 與 #106。用法: python3 check.py（在本資料夾）"""
import glob, os, numpy as np
R=np.random.default_rng(20261224); here=os.path.dirname(os.path.abspath(__file__))
P=here+'/research/probe/'; Q=here+'/research/price/'
def ci(b): return '[%.4f, %.4f]'%tuple(np.percentile(b,[2.5,97.5]))
# ---- #103
seeds=open(P+'seeds.txt').read().split(); G={}
for k in ('0','16','64'):
    G[k]={}
    for f in glob.glob(P+f'results/games/{k}-*.csv'):
        for l in open(f):
            r=l.strip().split(','); assert r[0] not in G[k]; G[k][r[0]]=[float(x) for x in r[1:]]
    assert set(G[k])==set(seeds)
G={k:np.array([v[s] for s in seeds]) for k,v in G.items()}; n=len(seeds)
print('#103 n',n,'unique',len(set(seeds)))
I=R.integers(n,size=(20000,n))
for k,v in G.items():
    x=v[:,0]; print(k,'mean %.2f sd %.2f best %d top-out %d <=170 %d <=175 %d'%(x.mean(),x.std(ddof=1),x.min(),(x>=999).sum(),(x<=170).sum(),(x<=175).sum()),'cpu/lock %.2f changes %.1f'%(v[:,6].sum()/x.sum(),v[:,3].mean()))
def luck(v): return np.c_[v[:,7::2].sum(1),v[:,8::2].sum(1)]
for a,b in (('0','64'),('0','16'),('16','64')):
    d=G[b][:,0]-G[a][:,0]; t=d.mean()/(d.std(ddof=1)/n**.5)
    X=luck(G[b])-luck(G[a]); K=np.arange(n)%10; adj=np.empty(n)   # 10-fold, paired regression (not the authors' method)
    for h in range(10):
        w=np.linalg.lstsq(np.c_[np.ones((K!=h).sum()),X[K!=h]],d[K!=h],rcond=None)[0]; adj[K==h]=d[K==h]-X[K==h]@w[1:]
    s=np.sign(d); print(f'{b}-{a}: {d.mean():.3f}',ci(d[I].mean(1)),'t=%.2f'%t,'| luck-adj %.3f'%adj.mean(),ci(adj[I].mean(1)))
g=-(G['64'][:,0]-G['0'][:,0])
print('sd ratio',ci(G['64'][I,0].std(1)/G['0'][I,0].std(1)),'share of 4.0/4.12: %.2f %.2f'%(g.mean()/4,g.mean()/(185.45*.8*.0278)))
print('salt is common: changes identical?',np.unique(G['64'][:,2]).size,'distinct tried counts')
# by shard: does effect vary
# ---- #106
S=open(Q+'seeds.txt').read().split(); T={}; E={}
for w,ss in (('wide',S[:64]),('own',S[64:])):
    T[w]={s:[] for s in ss}; E[w]={}
    for f in glob.glob(Q+f'results/boards/{w}-*.csv'):
        for l in open(f):
            r=l.strip().split(',')
            if r[1]=='end': assert r[0] not in E[w]; E[w][r[0]]=[float(x) for x in r[2:]]
            else: T[w][r[0]].append([float(x) for x in r[1:]])
    assert set(E[w])==set(ss)
# columns: 0 board 1 rank 2 hoped 3-5 narrow10/20/40 6-8 wide10/20/40
J={w:R.integers(64,size=(20000,64)) for w in T}
A={w:[np.array(v).reshape(-1,9) for v in d.values()] for w,d in T.items()}
def rat(w,num,den):
    a=np.array([num(x) for x in A[w]],float); b=np.array([den(x) for x in A[w]],float)
    return a.sum()/b.sum(), a[J[w]].sum(1)/b[J[w]].sum(1)
def m(w,f): return rat(w,lambda x:f(x).sum(),len)
def say(n,v): print(f'  {n:44s} {v[0]:+.4f}',ci(v[1]))
print('#106 seeds unique',len(set(S)),{w:(sum(map(len,A[w])),sum(e[0] for e in E[w].values())) for w in A})
for w in A:
    for i,c in enumerate(['hoped','n10','n20','n40','w10','w20','w40']): say(w+' '+c,m(w,lambda x:x[:,2+i]))
say('A-B',m('wide',lambda x:x[:,3]-x[:,5])); say('B-C',m('wide',lambda x:x[:,5]-x[:,8]))
C=m('wide',lambda x:x[:,8]); D=m('own',lambda x:x[:,8]); a=m('wide',lambda x:x[:,3]); b=m('wide',lambda x:x[:,5])
say('C-D',(C[0]-D[0],C[1]-D[1])); say('A-D',(a[0]-D[0],a[1]-D[1]))
say('(B-C)/A  the 80%',((b[0]-C[0])/a[0],(b[1]-C[1])/a[1])); say('C/A left',(C[0]/a[0],C[1]/a[1]))
say('(B-C)/(A-D) share of shortfall',((b[0]-C[0])/(a[0]-D[0]),(b[1]-C[1])/(a[1]-D[1])))
nD=m('own',lambda x:x[:,5]-x[:,8]); own=m('own',lambda x:x[:,3]); say('own (B-C)/A',(nD[0]/own[0],nD[1]/own[1]))
print(' other order: who first at 10 locks, then settlement under V2 Wide')
for w in A:
    say(w+' n10-w10',m(w,lambda x:x[:,3]-x[:,6])); say(w+' w10-w40',m(w,lambda x:x[:,6]-x[:,8])); say(w+' w10-w20',m(w,lambda x:x[:,6]-x[:,7])); say(w+' w20-w40',m(w,lambda x:x[:,7]-x[:,8]))
p=[m(w,lambda x:x[:,6]-x[:,8]) for w in A]; say('both sets w10-w40 (equal weight)',((p[0][0]+p[1][0])/2,(p[0][1]+p[1][1])/2))
f=12.7*1.85; say('D pieces',(D[0]*f,D[1]*f)); say('C pieces',(C[0]*f,C[1]*f)); say('A pieces',(a[0]*f,a[1]*f)); print('  measured 1.04 => rows per change %.4f'%(1.04/f))
for w in A:
    e=np.array(list(E[w].values())); pace=e[J[w],2].sum(1)/e[J[w],1].sum(1); p0=e[:,2].sum()/e[:,1].sum()
    for nme,c in (('n10',3),('n40',5),('w10',6),('w40',8)):
        s=np.array([x[:,c].sum() for x in A[w]]); say(f'{w} {nme} % of pace',(100*s.sum()/e[:,0].sum()/p0,100*s[J[w]].sum(1)/e[J[w],0].sum(1)/pace))
    # concentration
    q=np.quantile(np.vstack(A[w])[:,2],.75); print('  top quarter cut %.3f'%q)
    top=rat(w,lambda x:(x[:,8]*(x[:,2]>=q)).sum(),lambda x:(x[:,2]>=q).sum()); rest=rat(w,lambda x:(x[:,8]*(x[:,2]<q)).sum(),lambda x:(x[:,2]<q).sum())
    say(w+' top quarter w40',top); say(w+' rest w40',rest); say(w+' top-rest',(top[0]-rest[0],top[1]-rest[1])); 
    sh=rat(w,lambda x:(x[:,8]*(x[:,2]>=q)).sum(),lambda x:x[:,8].sum()); say(w+' share of top quarter',sh); print('    draws with total<=0: %.3f'%np.mean(m(w,lambda x:x[:,8])[1]<=0))
    r3=rat(w,lambda x:(x[:,5]*(x[:,2]>=q)).sum(),lambda x:x[:,5].sum()); say(w+' same share, narrow continuation',r3)
