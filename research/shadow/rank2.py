import numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')]); B,Q=4000,800
v=np.fromfile('rk.log.says','<f4').reshape(B,Q).astype(float); v=np.minimum(v,np.percentile(v,99.5)); q=np.fromfile('rk.log',R,Q)
h=[(q['holes']>>4*i&15).astype(int) for i in range(3)]; hand=q['hand'].astype(int); print('questions per first hole',np.bincount(h[0]))
a,b=np.arange(Q)<Q//2,np.arange(Q)>=Q//2; m=v[:3000].mean(0); d=v[3000:]-m; base=(d[:,b]**2).mean()
one=lambda x,n:np.eye(16)[x]
def go(name,F,l=3.):
    x=np.linalg.solve(F[a].T@F[a]+l*np.eye(F.shape[1]),F[a].T@d[:,a].T).T; e=d[:,b]-x@F[b].T; print(f'{name:46s} left {(e**2).mean():.4f}, explained {1-(e**2).mean()/base:.1%}')
H1,H2,H3,P=one(h[0],10),one(h[1],11),one(h[2],16),one(hand,7); c=np.ones((Q,1))
go('one number',c,.1); go('one for each first hole (10)',H1); go('... and each second hole (20)',np.c_[H1,H2]); go('... and each Hold (27)',np.c_[H1,H2,P]); go('Hold only (7)',P); go('... and each third hole (37)',np.c_[H1,H2,P,H3])
