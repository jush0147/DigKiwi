import numpy as np, sys, time
from look import *
P={0:[(0,0,0,0),(0,)],1:[(0,0)],2:[(0,0,0),(1,0,1),(0,1),(1,0)],3:[(0,0,1),(1,0)],4:[(1,0,0),(0,1)],5:[(0,0,0),(1,1,0),(0,0),(0,2)],6:[(0,0,0),(0,1,1),(0,0),(2,0)]}
def homes(D):
    g=D['g'].astype(np.int64); n=D['n']; r=np.arange(n); c=D['c']; h=np.where(g.any(1),6-np.argmax(g[:,::-1],1),0); H=h.copy()
    ok=(c[:,0]<10); open0=ok&(h[r,np.minimum(c[:,0],9)]==0); H[r[open0],c[open0,0]]=-1
    out={k:np.zeros((n,7),np.float32) for k in('dig','cleandig','clean','safe','least')}
    for p,forms in P.items():
        best=np.full(n,9.)
        for f in forms:
            k=len(f)
            for x in range(11-k):
                win=H[:,x:x+k]-np.array(f); y=win.max(1); gap=(y[:,None]-win).sum(1)
                dig=(y[:,None]+np.array(f)==-1).any(1)
                over=np.zeros(n,bool)
                for i in (0,1): over|=(c[:,i]>=x)&(c[:,i]<x+k)&~(dig&(i==0))
                out['dig'][:,p]=np.maximum(out['dig'][:,p],dig); out['cleandig'][:,p]=np.maximum(out['cleandig'][:,p],dig&(gap==0)); out['clean'][:,p]=np.maximum(out['clean'][:,p],gap==0); out['safe'][:,p]=np.maximum(out['safe'][:,p],(gap==0)&(~over)&(y+max(f)<=2))
                best=np.minimum(best,gap+1.*over+.5*np.maximum(y,0)-1.*dig)
        out['least'][:,p]=best
    may=(D['bag'][:,None]>>np.arange(7)&1)
    G={}
    for k,v in out.items():
        q=(v*may).sum(1)/may.sum(1); own=v[r,D['hold']]
        G['homes '+k]=np.hstack([v,v*may,v*hot(D['hold'],7),np.stack([v.sum(1),q,own,q*own,np.maximum(q,own)],1)]+([hot(v.sum(1).astype(int),8)] if k!='least' else [q[:,None]**2])).astype(np.float32)
    return G
if __name__=='__main__':
    D,E=load('b1.txt'),load('b2.txt'); F,G=parts(D),parts(E); names=['known','over the holes','row gaps','covered','digs now','tallest','row cells','holes apart','beside hole 0','steps']
    f,g=homes(D),homes(E); F.update(f); G.update(g); b=share(F,G,D,E,names)[0]; print('before %.1f%%'%(100*b),flush=True)
    for k in f: print('%-16s alone %5.1f%%, on top %5.1f%%'%(k,100*share(F,G,D,E,['known',k])[0],100*share(F,G,D,E,names+[k])[0]),flush=True)
    print('all on top %.1f%%'%(100*share(F,G,D,E,names+list(f))[0]))
