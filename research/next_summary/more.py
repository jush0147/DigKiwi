"""more.log: 16,000 boards that are not in the exam, asked the 400 questions of the exam."""
import numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')]); e=np.fromfile('exam.log',R); q=e[:400]; b=np.fromfile('boards.log',R)
c=np.random.default_rng(5).permutation(np.setdiff1d(np.unique(b['cap']),e['cap']))[:16000]; o=np.zeros(16000*400,R); o['cap']=np.repeat(c,400)
for k in ('hand','bag','holes'): o[k]=np.tile(q[k],16000)
o.tofile('more.log')
