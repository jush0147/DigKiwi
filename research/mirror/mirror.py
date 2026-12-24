import numpy as np
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
r=np.fromfile('../t3/boards.log',R); r=r[np.random.default_rng(3).permutation(len(r))[:200000]]
S=np.array([0,1,2,4,3,6,5])
m=r.copy(); c=np.zeros(len(r),'<u8')
for i in range(60): c|=((r['cap']>>np.uint64(i))&np.uint64(1))<<np.uint64(i//10*10+9-i%10)
m['cap']=c; m['hand']=S[r['hand']]
b=np.zeros(len(r),'u1')
for p in range(7): b|=((r['bag']>>p)&1).astype('u1')<<S[p].astype('u1')
m['bag']=b
h=np.zeros(len(r),'<u2')
for k in range(4):
    x=(r['holes']>>(4*k))&15; x=np.where(x<10,9-x,x); h|=(x<<(4*k)).astype('<u2')
m['holes']=h
r.tofile('x.log'); m.tofile('m.log'); print(np.unique(r['bag'])[:10], np.bincount((r['holes']&15)))
