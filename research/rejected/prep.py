"""prep.py LAMBDA starts|all LOG..   Writes LOG.aim, what a network on top of the same tables should say: what `dense` said plus the
discounted sum of the later surprises of its chain. `starts`: only the picked board of each chain is taught, the rest are unknown."""
import sys; sys.path.insert(0,'../elsewhere')
from nets import *
rec=np.dtype([('cap','<u8'),('delta','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
def rf(r):
    n=len(r); x=np.zeros((n,118),'f4'); x[:,:60]=(r['cap'][:,None]>>np.arange(60,dtype='u8')&np.uint64(1)); c=(r['holes'][:,None]>>np.arange(0,16,4)&15).astype(int); x[np.arange(n)[:,None],60+np.arange(4)*11+np.minimum(c,10)]=1; x[np.arange(n),104+r['hand']]=1; x[:,111:]=(r['bag'][:,None]>>np.arange(7)&1); return x
if __name__=='__main__':
    lam,which=float(sys.argv[1]),sys.argv[2]; net=load('../missed/dense.bin')
    for f in sys.argv[3:]:
        r=np.fromfile(f,rec); d=r['delta'].astype('f8'); n=len(r); nan=np.isnan(d); s=np.zeros(n); cur=np.nan
        # backwards within a chain, all chains at once by position from the end
        g=np.cumsum(nan)-nan; end=np.flatnonzero(nan); back=end[np.minimum(g,len(end)-1)]-np.arange(n); val=np.full(n,np.nan)
        for j in range(1,back.max()+1):
            m=np.flatnonzero(back==j); nxt=val[m+1] if j>1 else np.zeros(len(m)); val[m]=d[m]+lam*nxt
        v=np.concatenate([run(net,rf(r[i:i+65536])) for i in range(0,n,65536)]); aim=(v+val).astype('<f4')
        if which=='starts': first=np.r_[True,nan[:-1]]; aim[~first]=np.nan
        aim.tofile(f+'.aim'); ok=~np.isnan(aim); print(f,n,'boards,',ok.sum(),'to learn from, target sd %.4f, moved by %.4f sd %.4f'%(aim[ok].std(),val[ok].mean(),val[ok].std()))
