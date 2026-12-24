"""exam.log: the 1,600 boards and 400 questions, chosen as in research/shadow/rank.py.
boards.log: every other board with its own question. read.log: PAIRS other boards with other questions."""
import sys, numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')]); B,Q=1600,400
g=np.random.default_rng(0); r=np.concatenate([np.fromfile(f'teach/a{i}.log',R) for i in range(1,6)])
caps=g.permutation(np.unique(r['cap'][g.permutation(len(r))[:20000]]))[:B]; at=g.permutation(len(r))[:Q]; q=r[at]
out=np.zeros(B*Q,R); out['cap']=np.repeat(caps,Q)
for k in ('hand','bag','holes'): out[k]=np.tile(q[k],B)
out.tofile('exam.log')
ok=~np.isin(r['cap'],caps); ok[at]=False; r=r[ok]; r.tofile('boards.log')
n=int(sys.argv[1]); seen=np.unique(r['cap']); p=np.zeros(n,R); p['cap']=seen[g.integers(len(seen),size=n)]; j=g.integers(len(r),size=n)
for k in ('hand','bag','holes'): p[k]=r[k][j]
p.tofile('read.log'); print(len(r),'boards,',len(seen),'different')
