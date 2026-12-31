import numpy as np
PACE=.54; r=np.random.default_rng(11); B=[]
for l in open('data/head/main.csv'):
    h,*c=l.strip().split(';'); s=h.split(',')[0]; x=[np.array(y.split(','),float)[1:]/1000 for y in c]
    f=[y for y in x if len(y)==48]
    if len(c)==1 or not len(x[0]): B.append((s,None)); continue
    B.append((s,np.array([x[0]-y for y in f])))   # row0 = own = 0; saving of each other lock
print(len(B),'boards',len({b[0] for b in B}),'walks; with a real choice',sum(b[1] is not None and len(b[1])>1 for b in B))
seeds,at=np.unique([b[0] for b in B],return_inverse=True); k=len(seeds); n=np.bincount(at,minlength=k); W=r.multinomial(k,np.ones(k)/k,5000)
def say(t,v):
    m=v.mean()*100/PACE; q=(W@np.bincount(at,v,k))/(W@n)*100/PACE; print(f'  {t:34} {m:+.2f}% [{np.percentile(q,2.5):+.2f}, {np.percentile(q,97.5):+.2f}]'); return m
R=30; perms=[r.permutation(48) for _ in range(R)]; U={};L={}
for m in (6,8,12,16,24,32,36,40,48):
    u=np.zeros(len(B));lo=np.zeros(len(B))
    for i,(s,d) in enumerate(B):
        if d is None or len(d)<2: continue
        for p in perms[:1 if m==48 else R]:
            a=d[:,p[:m]].mean(1); j=a.argmax(); u[i]+=a[j]
            if m<48: lo[i]+=d[j,p[m:]].mean()
    u/=1 if m==48 else R; lo/=R; U[m]=u;L[m]=lo
for m in U:
    say(f'best mean of {m} (too high)',U[m]); 
    if m<48: say(f'  chosen on {m}, priced apart (low)',L[m])
x=np.log([1/m for m in U if m<48]); g=[np.log((U[m]-L[m]).mean()) for m in U if m<48]; a=np.polyfit(x[-5:],g[-5:],1); print('U-L falls as n^-%.2f; U-L at 48 extrapolated %.2f%%'%(a[0],np.exp(np.polyval(a,np.log(1/48)))*100/PACE))
for m0,m1 in ((24,48),(12,24),(16,32)): 
    for al in (1,.75,.5): say(f'{m0},{m1}: bias ~ n^-{al}',(2**al*U[m1]-U[m0])/(2**al-1))
gap=np.exp(np.polyval(a,np.log(1/48)))*100/PACE; print('Stein: truth = U48 - (U-L)48/(2a) = %.2f%%'%(U[48].mean()*100/PACE-gap/2/a[0]))
