import glob, numpy as np
def rd(fs):
    out=[]
    for f in fs:
        out.append([float(v) for v in open(f).read().strip().split(',')])
    return np.array(out)
R='w139/research/rare/'
seeds=[l.strip() for l in open(R+'odds/seeds.txt')]
import os
D=rd([R+f'odds/{s}.txt' for s in seeds if os.path.exists(R+f'odds/{s}.txt')])
C=rd(sorted(glob.glob(R+'plain/C/*.txt'))); A=rd(sorted(glob.glob('w138/research/rare/depth/plain/[0-9]*.txt')))
print(len(D),len(C),len(A)); 
def P(X,top): return {top-20+i:X[:,5+i] for i in range(21)}
d,c,a=P(D,156),P(C,163),P(A,161)
v=d[156]; n=len(v); se=v.std(ddof=1)/n**.5
print('p156',v.mean(),se/v.mean(),'t CI',v.mean()-2.16*se,v.mean()+2.16*se,'max share',v.max()/v.sum(),'ESS groups',v.sum()**2/(v**2).sum(),'openings sum',D[:,1].sum(),D[:,1])
rng=np.random.default_rng(9)
B=lambda n:rng.integers(0,n,(20000,n))
bd={t:x[B(n)].mean(1) for t,x in d.items()}
i=B(n);bd={t:x[i].mean(1) for t,x in d.items()}
i=B(len(C));bc={t:x[i].mean(1) for t,x in c.items()}
i=B(len(A));ba={t:x[i].mean(1) for t,x in a.items()}
q=lambda x:np.nanpercentile(x,[2.5,97.5])
print('boot',q(bd[156]))
# log-t bootstrap-ish
lse=se/v.mean(); print('log CI',v.mean()*np.exp(-2.16*lse),v.mean()*np.exp(2.16*lse))
for t in range(155,164):
    print(t,*[f'{x[t].mean():.2e} ({np.count_nonzero(x[t])}/{len(x[t])})' if t in x else '-' for x in (d,a,c)])
yr=365.25*86400
for T,k,name in((10.8,.777,'claimed'),(10.7,.852,'159 rule'),(6.0,.685,'5s floor'),(32.6,1,'Bound only'),(43.2,1,'never quit')):
    print(name,T,k,'yr',T/k/v.mean()/yr,'hours',T/k/v.mean()/3600)
need=10.8/(30*86400*.78); print('need',need, 'months',need/v.mean(), need/q(bd[156]))
def shift(L,n): return np.interp(np.log(n),L,np.arange(8),right=np.nan)
def L(e,f,g): return np.log(np.array([e[156]]+[f[t] for t in range(157,162)]+[g[162],g[163]]))
m=lambda x:{t:y.mean() for t,y in x.items()}
Lm=L(m(d),m(a),m(c)); 
with np.errstate(all='ignore'): Lb=L(bd,ba,bc).T
print('steps',np.exp(np.diff(Lm)))
for nm,k in(('month',1),('year',12),('10yr',120)):
    print(nm,shift(Lm,need/k),q([shift(l,need/k) for l in Lb]))
print('slope',np.exp((Lm[5]-Lm[0])/5),np.exp(q((Lb[:,5]-Lb[:,0])/5)))
# smooth: weighted line fit 156,158..162
x=np.array([0,2,3,4,5,6]);z=Lm[[0,2,3,4,5,6]];b=np.polyfit(x,z,1);print('line slope',np.exp(b[0]),'shift',(np.log(need)-b[1])/b[0])
X=shift(Lm,need)
print('scale model mean',156*184.3/(156+X), 'xs')
# ratio per-time uncertainty: keep factor
for f in(.55,1.25): print('need x',1/f,shift(Lm,need/f))
# shift model efficiency from 138
print('mean if tail gain per mean piece is e:',{e:round(184.3-X/e,1) for e in(.5,.7,.81,1,1.26)})
N=rd(sorted(glob.glob('w138/research/rare/depth/narrow/[0-9]*.txt')));nn=P(N,161)
i=B(len(N));bn={t:x[i].mean(1) for t,x in nn.items()}
for t in(159,160,161):
    r=nn[t].mean()/a[t].mean(); rb=bn[t]/ba[t]
    g=1.07*.86
    print(t,r,q(rb),'gain/expected (log)',np.log(r)/g,q(np.log(rb))/g)
