import csv,glob,numpy as np
from itertools import product
from scipy import stats
rng=np.random.default_rng(77)
D='d/'
def load(p):
    return {r[0]:[float(x) for x in r[1:]] for f in glob.glob(p) for r in csv.reader(open(f))}
def ci(d,l=.95):
    h=stats.t.ppf(.5+l/2,len(d)-1)*d.std(ddof=1)/len(d)**.5; return '%.3f [%.3f, %.3f]'%(d.mean(),d.mean()-h,d.mean()+h)
def arms(p,ks):
    A={k:load(p+k+'-*.csv') for k in ks}; s=sorted(set.intersection(*(set(a) for a in A.values())))
    X={k:np.array([A[k][i] for i in s]) for k in ks}
    for k in ks:
        n=X[k][:,0]; print(k,len(n),'%.3f sd %.3f min %d <=170 %d <=175 %d cpu %.3f'%(n.mean(),n.std(ddof=1),n.min(),(n<=170).sum(),(n<=175).sum(),X[k][:,1].sum()/n.sum()),'garb luck mean %.4f'%X[k][:,4::2].sum(1).mean())
    return X
def adj(X,a,b,cols):
    d=X[a][:,0]-X[b][:,0]
    Z=np.c_[[f(X[a])-f(X[b]) for f in cols]].T
    # regress difference on (difference of luck), no centring of luck => mean corrected
    n=len(d);o=np.empty(n);perm=rng.permutation(n)%2
    for h in(0,1):
        t=perm!=h; M=np.c_[np.ones(t.sum()),Z[t]]; w=np.linalg.lstsq(M,d[t],rcond=None)[0]; o[~t]=d[~t]-Z[~t]@w[1:]
    return d,o
P=lambda x:x[:,3::2].sum(1); G=lambda x:x[:,4::2].sum(1)
for name,p,ks,cmp in(('109',D+'109/research/leaf/results/',['plain','narrow','residual','more'],[('narrow','plain',.975),('residual','plain',.975),('narrow','more',.95),('more','plain',.95)]),
 ('113',D+'113/research/dense_leaf/results/',['plain','narrow','dense'],[('dense','narrow',.95),('dense','plain',.95),('narrow','plain',.95)])):
    print('==',name); X=arms(p,ks)
    for a,b,l in cmp:
        d,o=adj(X,a,b,[P,G]); _,q=adj(X,a,b,[P]); print(a,b,l,'raw',ci(d,l),'| both',ci(o,l),'| piece only',ci(q,l),'| piece only 95',ci(q))
print('== 110')
R=list(csv.DictReader(open(D+'110/research/v3_fast_narrow/blind_32.csv')));T={}
for r in R:T.setdefault(r['arm'],{})[r['seed']]=r
s=sorted(T['narrow_f32']);g=lambda a,c:np.array([float(T[a][i][c]) for i in s])
for a in T: print(a,g(a,'pieces').mean(),(g(a,'total_ms').sum()/g(a,'pieces').sum()).round(3),g(a,'mean_lock_ms').mean().round(3),g(a,'over_250').sum())
for a,b in(('narrow_p1000','narrow_f32'),('narrow_p1000','narrow_bag_grp'),('narrow_bag_grp','narrow_f32')):
    r=g(a,'mean_lock_ms')/g(b,'mean_lock_ms')-1; r2=g(a,'total_ms')/g(b,'total_ms')-1; print(a,b,'mean_lock',ci(100*r),'total',ci(100*r2),'same',(g(a,'pieces')==g(b,'pieces')).sum(),ci(g(a,'pieces')-g(b,'pieces')))
from scipy.stats import nct
sd=(X['narrow'][:,0]-X['plain'][:,0]).std(ddof=1);print('sd113',sd)
def pw(d,sd,n):
    nc=d/sd*n**.5;t=stats.t.ppf(.975,n-1);return 1-nct.cdf(t,n-1,nc)+nct.cdf(-t,n-1,nc)
for q in(5.1,5.4,5.7,5.8):print('power .44',q,pw(.44,q,64),'half',stats.t.ppf(.975,63)*q/8)
print('== 114');M={k:load(D+f'114/research/rare/tilt/mean-{k}.csv') for k in(0,1,2,4)}
q={k:np.array([r for r in csv.reader(open(D+f'114/research/rare/tilt/tail-{k}.csv'))],float)[:,5:] for k in M}
S=sorted(M[0])
print({k:(len(M[k]),np.mean([v[0] for v in M[k].values()])) for k in M},{k:v.shape for k,v in q.items()})
for k in(1,2,4):print(k,ci(np.array([M[k][i][0]-M[0][i][0] for i in S])))
for k in q:v=q[k][:,-1];print(k,'%.3g se %.2g top %.2f'%(v.mean(),v.std(ddof=1)/40**.5,v.max()/v.sum()))
I=lambda n:rng.integers(40,size=(n,40))
for t in(0,1,2,3):
  for k in(1,2,4):
    a,b=q[k][:,-1-t],q[0][:,-1-t];r=a[I(40000)].mean(1)/b[I(40000)].mean(1);print('<=',161-t,k,'%.2f'%(a.mean()/b.mean()),'98.3',np.percentile(r,[.8333,99.1667]).round(2),'95',np.percentile(r,[2.5,97.5]).round(2))
print('== 112');F={}
for f in glob.glob(D+'112s/research/batch/results/wall-*/wall.csv'):
    for r in csv.reader(open(f)):F.setdefault((r[0],r[1],int(r[2])),{})[int(r[3])]=(float(r[4]),float(r[5]))
print(sum(len(v) for v in F.values()),len(F))
def ext(v):
    a,b,c=v;z=(c-b)/(b-a); return c+(c-b)*z/(1-z) if 0<z<.9 else np.nan
for n in('a2.bin','small.bin+big.bin','small.bin+deep.bin'):
  for j in('16:9:0:0:0:0:0:30','16:9:0:2:16:0:0:30','16:9:0:3:16:0:0:30'):
    w=[x for x in(20,60,180) if (n,j,x) in F]
    if not w: continue
    s=sorted(F[n,j,w[0]]);Y=np.array([[F[n,j,x][i][1] for i in s] for x in w]);e=''
    if len(w)==3:
        B=[ext(Y[:,i].mean(1)) for i in rng.integers(len(s),size=(5000,len(s)))];e='%.1f'%ext(Y.mean(1)),np.nanpercentile(B,[2.5,97.5]).round(1),np.isnan(B).mean()
    print(n,j,len(s),Y.mean(1).round(2),e)
A='/home/user/rv-audit-recent/research/audit_recent/findings/'
N={int(r[0]):(float(r[1]),float(r[2]),r[3]) for r in csv.reader(open(A+'fan/fan10.csv'))}
j=('small.bin+big.bin','16:9:0:2:16:0:0:30');K=sorted(N)
O=F[(*j,180)];d=np.array([N[i][1]-O[i][1] for i in K]);r=np.array([N[i][0]-O[i][0] for i in K]);print(d.round(3),ci(d),'raw pieces',r,ci(r))
sg=np.array([abs((d*x).mean()) for x in product((1,-1),repeat=8)]);print('signflip p',(sg>=abs(d.mean())-1e-12).mean(),'t p',stats.ttest_1samp(d,0).pvalue,'wilcoxon',stats.wilcoxon(d[d!=0]).pvalue)
pub={int(r[3]):float(r[5]) for r in csv.reader(open(A+'fan/fan3.csv'))};print('fan3 file matches published',all(abs(pub[i]-O[i][1])<1e-9 for i in K))
V=[np.mean([F[(*j,w)][i][1] for i in K]) for w in(20,60,180)];print('8 seeds widths',np.round(V,2),'ext',ext(V),'fan10',np.mean([N[i][1] for i in K]),'40-seed w180',np.mean([v[1] for v in O.values()]))
f={}
for fn in('112/fan10.csv','112/refute_fan10more.csv'):
    for r in csv.reader(open(A+fn)):f[int(r[1]),int(r[2])]=float(r[5] if len(r)>7 else r[4])
for w in(20,60,180):
    k=[s for (x,s) in f if x==w];d=np.array([f[w,s]-F['a2.bin','16:9:0:0:0:0:0:30',w][s][1] for s in k]);print('a2 fan',w,len(k),d.round(2),ci(d))
