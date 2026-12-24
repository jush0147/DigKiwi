"""check.py D O : claim 1 coverage; claim 3 same features, same boards, same split, two tables x two targets"""
import sys, numpy as np
D, O = sys.argv[1:3]
b = open(D+'/capsall.bin','rb').read(); N = len(b)//12
caps = np.frombuffer(b,'<u8',N); cnt = np.frombuffer(b,'<u4',N,8*N).astype(float)
pos = {c:i for i,c in enumerate(caps.tolist())}
def mirror(c): return sum(int(format(c>>10*r&1023,'010b')[::-1],2)<<10*r for r in range(6))
def ranks(a):
    u,inv = np.unique(a,return_inverse=True)
    return np.array([pos.get(min(c,mirror(c)),N) for c in u.tolist()])[inv]
leaf = np.fromfile(D+'/l1.bin','<u8')[::2]; walk = np.fromfile(D+'/w1.bin','<u8')
for name,a in (('planned leaf',leaf),('played board',walk)):
    r = ranks(a); q = [ (x<7920).mean() for x in np.array_split(r,4)]
    s = np.sort(r); k = np.bincount(r[r<N])  # unlisted boards are rare ones, counted as beyond the half
    print(f'{name}: n {len(r)}, top 7920 {np.mean(r<7920):.4f} +- {np.std(q,ddof=1)/2:.4f} (4 threads), top 60k {np.mean(r<60000):.3f}, unlisted {np.mean(r==N):.4f}, half by leaf ranking {s[len(s)//2]+1}, half by own ranking {np.searchsorted(np.sort(k)[::-1].cumsum(),len(r)/2)+1}')
M=10000; c=caps[:M]; g=(c[:,None]>>np.arange(60,dtype='u8')&np.uint64(1)).astype(int).reshape(M,6,10)
top=np.where(g.any(1),6-g[:,::-1].argmax(1),0); clean=g.sum(1).__eq__(top).all(1)
def feats(idx):
    d=np.clip(np.diff(top[idx],axis=1),-4,4)+4; out=[np.ones((len(idx),1))]
    for w in (1,2,3):
        for i in range(10-w):
            code=sum(d[:,i+j]*9**j for j in range(w)); u,v,n=np.unique(code,return_inverse=True,return_counts=True)
            z=np.eye(len(u))[v]; out.append(z[:,n>=8])
    for r in range(6): out.append(((10-g[idx,r].sum(1))[:,None]==np.arange(11)).astype(float))
    return np.concatenate(out,1)
idx=np.flatnonzero(clean); F=feats(idx); w=cnt[:M][idx]; w=w/w.mean(); off=~np.eye(10,dtype=bool)
for name,f in (('solved kn10',D+'/kn10.atl'),('net cel2',O+'/cel2.atl')):
    t=np.frombuffer(open(f,'rb').read(),'<i2',offset=8+8*M).reshape(M,2,7,10,10)[idx,0]/2048
    each=t[:,:,off]; mean=np.stack([t[:,:,h,off[h]].mean(2) for h in range(10)],2)
    for tn,y in (('mean over 2nd hole',mean.reshape(len(idx),-1)),('every 2nd hole',each.reshape(len(idx),-1))):
        res=[]
        for seed in range(5):
            tr=np.random.default_rng(seed).permutation(len(idx))%2==0; a=F[tr]*np.sqrt(w[tr])[:,None]
            m=np.average(y[tr],axis=0,weights=w[tr]); W=np.linalg.solve(a.T@a+np.eye(F.shape[1]),a.T@((y[tr]-m)*np.sqrt(w[tr])[:,None]))
            z=y[~tr]; e=z-m-F[~tr]@W; v=w[~tr][:,None]; res.append(1-(e**2*v).sum()/((z-np.average(z,axis=0,weights=w[~tr]))**2*v).sum())
        print(f'{name}, {tn}: {np.mean(res):.3f} (splits {min(res):.3f}..{max(res):.3f})')
