"""How many numbers does a board need? Every board is asked the same questions (four holes, Hold, bag)
and the answers form a matrix. Its rank is the number of numbers that carry them all.
rank.py write NAME   then: limit NET says NAME.log   then: rank.py read NAME"""
import sys, numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
B,Q=4000,800; f=sys.argv[2]
if sys.argv[1]=='write':
    g=np.random.default_rng(0); r=np.concatenate([np.fromfile(f'teach/a{i}.log',R) for i in range(1,6)])
    caps=g.permutation(np.unique(r['cap'][g.permutation(len(r))[:20000]]))[:B]; q=r[g.permutation(len(r))[:Q]]
    out=np.zeros(B*Q,R); out['cap']=np.repeat(caps,Q)
    for k in ('hand','bag','holes'): out[k]=np.tile(q[k],B)
    out.tofile(f+'.log'); sys.exit()
v=np.fromfile(f+'.log.says','<f4').reshape(B,Q).astype(float); print('largest',v.max().round(1),'spread',v.std().round(2))
v=np.minimum(v,np.percentile(v,99.5)); tr,te=v[:3000],v[3000:]; a,b=np.arange(Q)<Q//2,np.arange(Q)>=Q//2
m=tr.mean(0); U,s,W=np.linalg.svd(tr-m,full_matrices=False); base=((te-m)[:,b]**2).mean()
print(f'before: {base:.4f} rows^2 on boards and questions never used to place the board')
for k in (1,2,3,5,8,12,20,30,50,80):
    A=W[:k].T; x=np.linalg.solve(A[a].T@A[a]+1e-6*np.eye(k),A[a].T@(te-m)[:,a].T).T; e=((te-m)[:,b]-x@A[b].T); print(f'{k:3d} numbers: left {(e**2).mean():.4f}, explained {1-(e**2).mean()/base:.1%}')
