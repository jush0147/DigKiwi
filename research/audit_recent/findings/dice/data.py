"""Published data only. python3 -I data.py"""
import csv,glob,numpy as np
from scipy import stats
B='WORK/audit/'
def load(d,k):
    r=[x for f in glob.glob(f'{d}/{k}-*.csv') for x in csv.reader(open(f))]
    r.sort(key=lambda x:int(x[0])); return np.array([[float(v) for v in x[1:]] for x in r]),[x[0] for x in r]
for N,d,arms,pairs in(('113',B+'113/research/dense_leaf/results',('plain','narrow','dense'),(('dense','narrow'),('dense','plain'),('narrow','plain'))),
                ('109',B+'109/research/leaf/results',('plain','narrow','residual','more'),(('narrow','plain'),('residual','plain'),('narrow','more')))):
    A={k:load(d,k)[0] for k in arms}; n=len(A['plain'])
    g={k:v[:,4::2] for k,v in A.items()}; p={k:v[:,3::2] for k,v in A.items()}
    print('==',N,n)
    for k in arms:
        t=g[k].mean(0)/(g[k].std(0,ddof=1)/n**.5); tt=g[k].sum(1)
        print(f'{k:8s} garbage t by stage',t.round(1),'stage means',g[k].mean(0).round(3),f'total {tt.mean():+.3f} se {tt.std(ddof=1)/n**.5:.3f}')
    # multiplicity: arms share seeds, so test the arm mean
    for nm,q in(('garbage',g),('piece',p)):
        m=np.mean([q[k] for k in arms],0); t=m.mean(0)/(m.std(0,ddof=1)/n**.5); c=np.cov(m.T)/n
        print(f'  arm mean {nm}: t',t.round(1),f'max|t| Bonferroni-6 p {min(1,6*2*stats.norm.sf(abs(t).max())):.1e}, joint chi2_6 p {stats.chi2.sf(m.mean(0)@np.linalg.solve(c,m.mean(0)),6):.1e}')
    for a,b in pairs:
        y=A[a][:,0]-A[b][:,0]; P=(p[a]-p[b]).sum(1); G=(g[a]-g[b]).sum(1)
        def fit(*c):
            X=np.c_[(np.ones(n),)+c]; w=np.linalg.lstsq(X,y,rcond=None)[0]; r=y-X@w; s=(r.var(ddof=X.shape[1])*np.linalg.inv(X.T@X)[0,0])**.5
            return w,s
        w2,s2=fit(P,G); w1,s1=fit(P); sr=y.std(ddof=1)/n**.5; sg=G.std(ddof=1)/n**.5
        print(f'  {a}-{b}: raw {y.mean():+.3f} se {sr:.3f} | piece only {w1[0]:+.3f} [{w1[0]-1.96*s1:+.3f},{w1[0]+1.96*s1:+.3f}] | both {w2[0]:+.3f} [{w2[0]-1.96*s2:+.3f},{w2[0]+1.96*s2:+.3f}] | garbage diff {G.mean():+.3f} se {sg:.3f}, moves estimate {-w2[2]*G.mean():+.3f}, 95% worst {abs(w2[2])*(abs(G.mean())+1.96*sg):.3f} | coef {w2[1]:.2f} {w2[2]:.2f}')
