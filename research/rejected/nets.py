import gzip,sys,itertools,numpy as np
R='/home/user/digkiwi-batch/research/batch/results/';D='/home/user/digkiwi-arena/research/arena/opus/'
SWAP=np.array([0,1,2,4,3,6,5])
def load(p):
    v=open(p,'rb').read(); assert v[:4]==b'DENS'; n=int.from_bytes(v[4:8],'little'); s=np.frombuffer(v,'<u4',n+1,8).astype(int); w=np.frombuffer(v,'<f4',offset=8+4*(n+1)); L=[]
    for a,b in zip(s,s[1:]): L.append((w[:a*b].reshape(a,b),w[a*b:a*b+b])); w=w[a*b+b:]
    assert not len(w); return L
def feats(B,flip=False):
    lo,hi,hold,bag=[B[:,i].astype(np.int64) for i in range(4)]; c=B[:,4:8].astype(int); cap=lo|hi<<30; n=len(B)
    cells=(cap[:,None]>>np.arange(60)&1).astype('f4'); b=(bag[:,None]>>np.arange(7)&1).astype('f4')
    if flip: cells=cells.reshape(-1,6,10)[:,:,::-1].reshape(-1,60); c=np.where(c<10,9-c,c); hold=SWAP[hold]; b=b[:,SWAP]
    x=np.zeros((n,118),'f4'); x[:,:60]=cells; x[np.arange(n)[:,None],60+np.arange(4)*11+np.minimum(c,10)]=1; x[np.arange(n),104+hold]=1; x[:,111:]=b; return x
def run(L,x):
    x=np.clip(x@L[0][0]+L[0][1],0,1)
    for i,(w,b) in enumerate(L[1:],1):
        y=(x if i==1 else np.maximum(x,0))@w+b; x=x+y if y.shape==x.shape and i>1 else y
    return x[:,0]
def data(f,g):
    K,Y,B={},[],[]
    bl=[l.split(',') for l in gzip.open(D+g,'rt')]; one={(v[0],v[1]) for v in bl if bin(int(float(v[5]))).count('1')==1}
    b={}; 
    for v in bl: b.setdefault((v[0],v[1]),[]).append([float(x) for x in v[2:10]])
    y={}
    for l in gzip.open(D+f,'rt') if f.endswith('gz') else open(f):
        v=l.split(',')
        if len(v)==9: y.setdefault((v[0],v[1]),[]).append([float(x) for x in v[2:]])
    k=[q for q in y if len(y[q])==4 and q not in one]
    return np.array([y[q] for q in k]),np.array([b[q] for q in k])
