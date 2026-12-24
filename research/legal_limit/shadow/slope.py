"""Does a player mean what it says? slope.py LOG=NET..   LOG from CLEAN=1 exit_value log, played with tables+NET where NET gives the
whole value. Regresses what later play showed (lambda 0.7, luck off) on the score. A slope of 1 is honest, below 1 exaggerates."""
import sys
import numpy as np
def slope(x,y):
    x=np.asarray(x,float); y=np.asarray(y,float); k=~(np.isnan(x)|np.isnan(y)); x=x[k]; y=y[k]; return float(((x-x.mean())*(y-y.mean())).mean()/x.var())
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
def net(p):
    b=open(p,'rb').read(); n=np.frombuffer(b,'<u4',1,4)[0]; s=np.frombuffer(b,'<u4',n+1,8); w=np.frombuffer(b,'<f4',offset=8+4*(n+1)); L=[]
    for a,c in zip(s,s[1:]):
        L.append((w[:a*c].reshape(a,c),w[a*c:a*c+c])); w=w[a*c+c:]
    assert not len(w); return b[:4].decode(),L
def feat(r,see):
    cap=r['cap'].copy()
    if see[:3]=='sha':
        for k in (10,20,40): cap|=cap>>np.uint64(k)
    x=np.zeros((len(r),118),'f4'); x[:,:60]=(cap[:,None]>>np.arange(60,dtype='u8'))&np.uint64(1)
    c=(r['holes'][:,None]>>np.arange(0,16,4))&15; i=np.arange(len(r))
    for k in range(4): x[i,60+11*k+np.minimum(c[:,k],10)]=1
    x[i,104+r['hand']]=1; x[:,111:]=(r['bag'][:,None]>>np.arange(7))&1; return x
def say(N,r):
    see,L=N; x=feat(r,see); x=np.clip(x@L[0][0]+L[0][1],0,1)
    for a,b in L[1:-1]: x=np.maximum(x@a+b,0)
    return (x@L[-1][0]+L[-1][1])[:,0]
def aim(d,lam=.7):
    m=np.nanmean(d); out=np.empty(len(d)); s=np.nan
    for i in range(len(d)-1,-1,-1):
        s=np.nan if np.isnan(d[i]) else d[i]-m+(0 if np.isnan(s) else lam*s); out[i]=s
    return out
for f,k in (x.split('=') for x in sys.argv[1:]):
    r=np.fromfile(f,R); v=say(net(k),r); a=aim(r['d']); ok=~np.isnan(a); d=r['d'][ok]
    c=np.corrcoef(d[:-1],d[1:])[0,1]
    print(f'{f}: value sd {v[ok].std():.3f}  surprise sd {d.std():.3f} mean {d.mean():+.4f} next-corr {c:+.3f}  target-on-value slope {slope(v[ok],v[ok]+a[ok]):.3f}  error {np.mean(a[ok]**2):.3f}')
    q=np.quantile(v[ok],[.1,.3,.5,.7,.9]); b=np.digitize(v[ok],q); print('   by value: said',[round(float(v[ok][b==i].mean()),2) for i in range(6)],'should be',[round(float((v+a)[ok][b==i].mean()),2) for i in range(6)])
