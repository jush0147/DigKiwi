# spread of lessons from ordinary walks, by window length and with the luck taken off: var.py "FILES"
import numpy as np,glob,sys
T=[('one','<u8'),('two','<u8'),('w','<i2'),('l','<i2')]; Y={}
for f in glob.glob(sys.argv[1]):
    b=open(f,'rb').read(); a=np.frombuffer(b[:len(b)//20*20],dtype=T); w=a['w']/1000; l=a['l']/1000; d=(a['one']>>np.uint64(63)).astype(float)
    p=np.r_[0,np.cumsum(.535-d)]; q=np.r_[0,np.cumsum(l)]
    for n in (1,2,4,8,16,32): Y.setdefault(n,[]).append(np.c_[p[n:-1]-p[:-n-1]+w[n:]-w[:-n],q[n:-1]-q[:-n-1]])
for n,y in Y.items(): y=np.concatenate(y); b=np.cov(y.T); print(n,len(y),'mean',(y.sum(1)).mean().round(3),'sd raw %.3f, luck off %.3f, best factor %.2f -> %.3f'%(y[:,0].std(),y.sum(1).std(),-b[0,1]/b[1,1],(b[0,0]-b[0,1]**2/b[1,1])**.5))
