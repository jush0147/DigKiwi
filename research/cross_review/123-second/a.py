import json,glob,csv,itertools,numpy as np
from scipy import stats
D='/tmp/claude-0/s/041741265600/scratchpad/review/a122b/d/'; g=np.random.default_rng(99)
def ci(x): x=np.asarray(x,float); m=x.mean(); h=stats.t.ppf(.975,len(x)-1)*x.std(ddof=1)/len(x)**.5; return '%+.3f [%+.3f,%+.3f]'%(m,m-h,m+h)
print('--115'); A={}
for f in('results','suffix_ablation'):
  for l in open(D+f'115/research/info_horizon/{f}.jsonl'):
    x=json.loads(l); A.setdefault(x['arm'],{})[str(x['seed'])]=x['pieces']
S=sorted(A['legal']); a={k:np.array([v[s] for s in S],float) for k,v in A.items() if set(v)==set(S)}
print({k:(len(v),v.mean().round(2)) for k,v in a.items()})
for p,q in(('piece','legal'),('hole_inf','legal'),('hole9','legal'),('piece','hole9'),('both','legal'),('both_s6','legal'),('both_s6','both')):print(p,q,ci(a[p]-a[q]))
I=a['both']-a['hole_inf']-a['piece']+a['legal'];se=I.std(ddof=1)/128**.5
print('inter',ci(I),'90%%CI %.2f %.2f'%(I.mean()-1.657*se,I.mean()+1.657*se),'min detectable80 %.2f'%(se*(1.979+.845)))
print('--117'); F={r['seed']:r for r in csv.DictReader(open(D+'atlas/research/atlas/results/fewest.csv'))}
B=np.array([float(F[s]['beam_240000']) for s in S]);print(ci(B),'<=157 by width',[sum(int(F[s][w])<=157 for s in S) for w in('beam_600','beam_6000','beam_60000','beam_240000')],'r',np.corrcoef(B,a['legal'])[0,1], stats.binomtest(5,128).proportion_ci())
R=list(csv.DictReader(open(D+'old/g.csv'))); print(R[0])
def load(p):
  o={}
  for f in glob.glob(D+p):
    k=f.split('/')[-1].rsplit('-',1)[0]
    for v in csv.reader(open(f)): o.setdefault(k,{})[v[0]]=[float(z) for z in v[1:]]
  return o
for lab,p in(('109','109/research/leaf/results/*.csv'),('113','113/research/dense_leaf/results/*.csv')):
  o=load(p); s=sorted(set.intersection(*map(set,o.values()))); X={k:np.array([v[i] for i in s]) for k,v in o.items()}; print('--',lab,len(s),{k:v.shape for k,v in X.items()})
  for u,v in itertools.combinations(X,2):
    d=X[u]-X[v]; y=d[:,0]; P=d[:,3::2].sum(1); G=d[:,4::2].sum(1)
    def fit(*c):
      M=np.c_[(np.ones(len(y)),)+c]; w=np.linalg.lstsq(M,y,rcond=None)[0]; r=y-M@w; s2=(r@r/(len(y)-M.shape[1])*np.linalg.inv(M.T@M)[0,0])**.5; return w,s2
    w1,s1=fit(P);w2,s2=fit(P,G);sg=G.std(ddof=1)/len(G)**.5
    print(u,v,'r %.2f raw %+.3f piece-only %+.3f [%+.3f,%+.3f] both %+.3f | Gdiff %+.3f±%.3f worst %.3f'%(np.corrcoef(X[u][:,0],X[v][:,0])[0,1],y.mean(),w1[0],w1[0]-1.96*s1,w1[0]+1.96*s1,w2[0],G.mean(),sg,abs(w2[2])*(abs(G.mean())+1.96*sg)))
  X113=X;s113=s
print('--119'); H=list(csv.DictReader(open(D+'atlas/research/atlas/results/holes.csv'))); e={}
cr=lambda h:(lambda x:(abs(np.diff(x))==1).sum()+(x[2:]==x[:-2]).sum())(np.array(list(map(int,h))))
for r in H:e.setdefault(r['holes'],[]).append(float(r['locks']))
Y=np.array([v for v in e.values()]);c=np.array([cr(h) for h in e]);
def st(i):
  y=Y[i]; m=y.mean(); cov=((y[:,0]-m)*(y[:,1]-m)).mean()*len(y)/(len(y)-1); var=((y-m)**2).mean(); sl=np.polyfit(c[i],y.mean(1),1)[0]; return cov/var,2*cov**.5,sl,(sl**2*c[i].var())/cov,2*sl*c[i].std()
bs=np.array([st(g.integers(len(Y),size=len(Y))) for _ in range(3000)])
print(Y.shape,'share,2sd,slope,crowd share(in-sample),2sd crowd',np.round(st(np.arange(len(Y))),3),np.percentile(bs,[2.5,97.5],axis=0).round(3).tolist())
hs={r['seed']:cr(r['holes']) for r in csv.DictReader(open(D+'atlas/research/atlas/results/seed-holes.csv'))}
x=np.array([hs[q] for q in S]);l=stats.linregress(x,B);print('128 slope',l.slope,l.rvalue**2,'2sd',2*l.slope*x.std())
for k in X113:l=stats.linregress([hs[q] for q in s113],X113[k][:,0]);print(k,l.slope,l.rvalue**2)
print('--120'); G={}
for f in glob.glob(D+'b120/research/batch/results/glimpse-k*/games.csv'):
  k=f.split('glimpse-')[1].split('/')[0].rsplit('-',1)[0]
  for v in csv.reader(open(f)):G.setdefault(k,{})[v[0]]=float(v[1])
G={k:np.array([v[q] for q in S]) for k,v in G.items()}
for k in G:print(k,G[k].mean().round(2),ci(G[k]-G['k6']))
print('k8-k6d9',ci(G['k8']-G['k6d9']),'k20w',ci(G['k20w']-G['k20']),'k70w',ci(G['k70w']-G['k70']),'s6-k10',ci(a['both_s6']-G['k10']),'legal r',np.corrcoef(a['legal'],G['k6'])[0,1])
K=[6,8,10,14,20,30,45,70];M=[G['k%d'%k].mean() for k in K]
for n,end in(('w256',M[-1]),('w1024',G['k70w'].mean()),('all',B.mean())):print(n,np.interp((M[0]+end)/2*-1,[-m for m in M],K)-6 if n!='w256' else np.interp(-(M[0]+end)/2,[-m for m in M[:5]],K[:5])-6)
print('--118');T={'cel2':[198.79,198.39,199.77,199.37],'kn':[200.04,200.69,200.68,200.47]};print(ci(np.subtract(T['kn'],T['cel2'])))
