import numpy as np
def load(f):
    raw=[l.split() for l in open(f)]
    cap=np.array([int(r[0]) for r in raw],np.uint64); x=np.array([[int(v) for v in r[1:8]] for r in raw]); y=np.array([[float(r[8]),float(r[9])] for r in raw])
    n=len(cap); g=((cap[:,None]>>np.arange(60,dtype=np.uint64))&np.uint64(1)).astype(np.int8).reshape(n,6,10)
    return dict(g=g,hold=x[:,0],bag=x[:,1],c=x[:,2:6],digs=x[:,6],y=y[:,0],w=y[:,1],n=n)
def hot(i,k): 
    o=np.zeros((len(i),k),np.float32); o[np.arange(len(i)),np.clip(i,0,k-1)]=1; return o
def parts(D):
    g=D['g']; n=D['n']; r=np.arange(n); c=D['c']
    h=np.where(g.any(1),6-np.argmax(g[:,::-1],1),0)
    F={}
    F['known']=np.hstack([hot(D['hold'],7),(D['bag'][:,None]>>np.arange(7)&1),hot(D['bag'].astype(int),128)[:,[127]]]).astype(np.float32)
    F['holes apart']=np.hstack([hot(np.where((c[:,i]<10)&(c[:,j]<10),abs(c[:,i]-c[:,j]),10),11) for i,j in ((0,1),(1,2),(2,3),(0,2))])
    F['hole columns']=np.hstack([hot(c[:,i],11) for i in range(4)])
    F['cells']=np.stack([g.sum((1,2)),g.sum((1,2))**2],1).astype(np.float32)
    F['covered']=np.stack([h.sum(1)-g.sum((1,2)),(h.sum(1)-g.sum((1,2))>0)],1).astype(np.float32)
    d=np.diff(h,axis=1); F['steps']=sum(hot(d[:,i]+5,11) for i in range(9))
    F['row cells']=np.hstack([hot(g[:,y].sum(1),10) for y in range(4)])
    e=1-g; runs=e[:,:,0]+((e[:,:,1:]==1)&(e[:,:,:-1]==0)).sum(2); F['row gaps']=np.hstack([hot(runs[:,y],6) for y in range(4)])
    F['tallest']=hot(h.max(1),7)
    pad=np.hstack([np.full((n,1),7),h,np.full((n,2),7)])
    at=lambda i,o:np.where(c[:,i]<10,pad[r,np.minimum(c[:,i],10)+1+o],0)
    F['over the holes']=np.hstack([hot(at(i,0),7) for i in range(4)])
    for i in range(3):
        a,b,m=at(i,-1),at(i,1),at(i,0); F['beside hole %d'%i]=hot((np.clip(a-m,-3,3)+3)*7+np.clip(b-m,-3,3)+3,49)
    D7=(D['digs'][:,None]>>np.arange(7)&1); F['digs now']=np.hstack([D7,D7*(D['bag'][:,None]>>np.arange(7)&1),D7*hot(D['hold'],7),hot(D7.sum(1),8)]).astype(np.float32)
    return F
def share(F,G,D,E,names,l2=3.):
    A=np.hstack([np.ones((D['n'],1),np.float32)]+[F[k] for k in names]); B=np.hstack([np.ones((E['n'],1),np.float32)]+[G[k] for k in names])
    s=np.sqrt(D['w'])[:,None]; M=(A*s).T@(A*s)+l2*np.eye(A.shape[1]); b=np.linalg.solve(M,(A*D['w'][:,None]).T@D['y'])
    e=E['y']-B@b; w=E['w']/E['w'].sum(); m=(w*E['y']).sum(); return 1-(w*(e-(w*e).sum())**2).sum()/(w*(E['y']-m)**2).sum(),A.shape[1]
if __name__=='__main__':
    import time; t=time.time()
    D,E=load('b1.txt'),load('b2.txt'); F,G=parts(D),parts(E); print('ready %.0f s'%(time.time()-t),flush=True)
    names=list(F); print('all: %.1f%% with %d numbers'%(100*share(F,G,D,E,names)[0],share(F,G,D,E,names)[1]))
    for k in names: print('%-16s alone with known %5.1f%%, without it %5.1f%%'%(k,100*share(F,G,D,E,['known']+[k] if k!='known' else [k])[0],100*share(F,G,D,E,[q for q in names if q!=k])[0]),flush=True)
    got=['known']; 
    while len(got)<8:
        v,k=max((share(F,G,D,E,got+[k])[0],k) for k in names if k not in got); got.append(k); print('greedy: + %-16s %.1f%%'%(k,100*v),flush=True)
