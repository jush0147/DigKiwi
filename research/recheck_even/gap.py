"""gap.py FILES..   Noise of the vote between the two best locks over 24 draws of 48 futures: usual and even. Milli-rows."""
import sys,numpy as np
A=[]
for f in sys.argv[1:]:
    for l in open(f):
        r=l.rstrip('\n').split('\t'); a,b=[np.array(x.split(','),float)*1000 for x in r[3:]]; A.append((a.mean(),b.mean(),a.var(ddof=1),b.var(ddof=1)))
A=np.array(A); R=np.random.default_rng(1); I=R.integers(0,len(A),(5000,len(A))); A=A[~np.isnan(A).any(1)]; I=R.integers(0,len(A),(5000,len(A)))
q=np.percentile(A[I,3].mean(1)/A[I,2].mean(1),[2.5,97.5]); d=A[:,1]-A[:,0]; se=d.std(ddof=1)/len(d)**.5
print(f'{len(A)} boards with a second lock within 600: noise of the gap {A[:,2].mean()**.5:.1f} usual, {A[:,3].mean()**.5:.1f} even; variance ratio {A[:,3].mean()/A[:,2].mean():.2f} [{q[0]:.2f}, {q[1]:.2f}]; mean gap {A[:,0].mean():.1f} and {A[:,1].mean():.1f}, difference {d.mean():+.2f} [{d.mean()-1.96*se:+.2f}, {d.mean()+1.96*se:+.2f}]; board by board largest |z| {np.max(abs(d)/((A[:,2]+A[:,3])/24+1e-9)**.5):.1f}')
