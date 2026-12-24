import re, os
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'check.py')).read().split("print('== arms')")[0])
def hot(M): n,p=M.shape; m=M.mean(0); t=n*m@np.linalg.solve(np.cov(M.T),m); return float(stats.f.sf(t*(n-p)/(p*(n-1)),p,n-p))
def load(p):
    d={}
    for f in glob.glob(p):
        for l in open(f):
            r=l.strip().split(',');d[r[0]]=[float(v) for v in r[1:]]
    return d
W={k:load(os.path.dirname(os.path.abspath(__file__))+f'/research/dense_leaf/results/{k}-*.csv') for k in('plain','narrow','dense')}
s2=sorted(W['plain']); W={k:np.array([v[s] for s in s2]) for k,v in W.items()}
z=lambda M:(M.mean(0)/(M.std(0,ddof=1)/len(M)**.5)).round(2)
for nm,D in(('109',A),('113',W)):
    m=np.mean([v[:,3:] for v in D.values()],0)
    print(nm,'arm-averaged slots: piece z',z(m[:,::2]),'garbage z',z(m[:,1::2]),'means',m[:,1::2].mean(0).round(3),'joint p',hot(m))
    print('  totals piece,garbage mean',m[:,::2].sum(1).mean().round(3),m[:,1::2].sum(1).mean().round(3),'z',z(np.c_[m[:,::2].sum(1),m[:,1::2].sum(1)]))
    ks=list(D)
    for a in ks:
        for b in ks:
            if a<b:
                q=D[a][:,3:]-D[b][:,3:]; t=np.c_[q[:,::2].sum(1),q[:,1::2].sum(1)]
                print('  diff',a,b,'totals',t.mean(0).round(3),z(t),'p',round(hot(t),3),'12-slot p',round(hot(q),3))
print('== piece-only adjustment: exact enumeration, no judge dice')
n=lambda D,k:D[k][:,0]
def cf(D,cols):
    half=np.arange(len(next(iter(D.values()))))%2;Zs={k:np.c_[tuple(D[k][:,3+c::2].sum(1) for c in cols)] for k in D};F={k:np.empty(len(half)) for k in D}
    for h in(0,1):
        t=half!=h;X=np.vstack([Zs[k][t]-Zs[k][t].mean(0) for k in D]);y=np.hstack([n(D,k)[t]-n(D,k)[t].mean() for k in D]);w=np.linalg.lstsq(X,y,rcond=None)[0]
        for k in D:F[k][~t]=n(D,k)[~t]-Zs[k][~t]@w
    return F
for nm,D,PP in(('109',A,[('narrow','plain',97.5),('residual','plain',97.5),('narrow','more',95),('more','plain',95),('residual','more',95)]),('113',W,[('narrow','plain',97.5),('dense','narrow',97.5)])):
    for lab,c in(('both',(0,1)),('piece only',(0,)),('garbage only',(1,))):
        F=cf(D,c)
        for a,b,q in PP:
            d=F[a]-F[b];s=d.std(ddof=1)/len(d)**.5;x=stats.norm.ppf(.5+q/200);print(nm,lab,a,b,f'{d.mean():+.3f} [{d.mean()-x*s:+.3f},{d.mean()+x*s:+.3f}] sd {d.std(ddof=1):.2f}')
print('== do offsets repeat across the two seed sets (same dice, seed 1)?')
g1=np.mean([v[:,4::2].mean(0) for v in A.values()],0);g2=np.mean([v[:,4::2].mean(0) for v in W.values()],0);print(g1.round(3),g2.round(3),'corr',np.corrcoef(g1,g2)[0,1].round(2))
