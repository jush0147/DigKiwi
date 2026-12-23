"""err.py LESSONS NET..   squared error of dense nets on lessons (mean taken off), also averaged with the mirror"""
import sys, numpy as np, torch
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
SWAP=np.array([0,1,2,4,3,6,5])
def feats(r,flip):
    x=np.zeros((len(r),118),'f4'); c=(r['cap'][:,None]>>np.arange(60,dtype='u8')&np.uint64(1)).astype('f4')
    h=(r['holes'][:,None].astype(int)>>np.arange(0,16,4)&15); hand=r['hand'].astype(int); b=(r['bag'][:,None]>>np.arange(7)&1)
    if flip: c=c.reshape(-1,6,10)[:,:,::-1].reshape(-1,60); h=np.where(h<10,9-h,h); hand=SWAP[hand]; b=b[:,SWAP]
    x[:,:60]=c; i=np.arange(len(r)); 
    for k in range(4): x[i,60+11*k+np.minimum(h[:,k],10)]=1
    x[i,104+hand]=1; x[:,111:]=b; return torch.from_numpy(x)
def load(p):
    raw=open(p,'rb').read(); n=np.frombuffer(raw,'<u4',1,4)[0]; s=np.frombuffer(raw,'<u4',n+1,8); w=np.frombuffer(raw,'<f4',offset=12+4*n); L=[]
    for a,b in zip(s,s[1:]): a,b=int(a),int(b); L.append((torch.tensor(w[:a*b].reshape(a,b).T.copy()),torch.tensor(w[a*b:a*b+b].copy()))); w=w[a*b+b:]
    return L
def run(L,x):
    for i,(w,b) in enumerate(L):
        y=(x if i<2 else torch.relu(x))@w.T+b
        x=y.clamp(0,1) if i==0 else x+y if i>1 and y.shape==x.shape else y
    return x[:,0].numpy()
if __name__=='__main__':
    r=np.fromfile(sys.argv[1],R); y=np.fromfile(sys.argv[1]+'.aim','<f4'); ok=~np.isnan(y); r,y=r[ok],y[ok]
    x,m=feats(r,0),feats(r,1); print(f'{len(y)} lessons, var {y.var():.4f}'); P={}
    for p in sys.argv[2:]:
        L=load(p); a=run(L,x); b=(a+run(L,m))/2; e=y-a; f=y-b; P[p]=e
        print(f'{p:28s} mean {e.mean():+.3f}  error {e.var():.4f} ± {(e-e.mean()).__pow__(2).std()/len(e)**.5:.4f}  with mirror {f.var():.4f}')
