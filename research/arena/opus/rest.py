import numpy as np
from look import *
from homes import homes
D,E=load('b1.txt'),load('b2.txt')
def full(D):
    F=parts(D); F.update(homes(D)); g=D['g']; n=D['n']; r=np.arange(n); c=D['c']; h=np.where(g.any(1),6-np.argmax(g[:,::-1],1),0); G={}
    A=np.hstack([F[k] for k in ['known','over the holes','row gaps','covered','digs now','tallest','row cells','holes apart','beside hole 0','beside hole 1','steps','homes least','homes cleandig']])
    at=lambda i:np.where(c[:,i]<10,h[r,np.minimum(c[:,i],9)],7)
    a,b,d=at(0),at(1),at(2); runs=lambda y:(lambda e:e[:,0]+((e[:,1:]==1)&(e[:,:-1]==0)).sum(1))(1-g[:,y]); cov=np.minimum(h.sum(1)-g.sum((1,2)),5)
    G['heights over holes 0,1']=hot(np.minimum(a,4)*8+b,40); G['over 0,1,2']=hot(np.minimum(a,3)*25+np.minimum(b,4)*5+np.minimum(d,4),100)
    G['over 0 x apart 0,1']=hot(np.minimum(a,3)*11+np.where(c[:,1]<10,abs(c[:,0]-c[:,1]),10),44); G['over 1 x apart 0,1']=hot(np.minimum(b,4)*11+np.where(c[:,1]<10,abs(c[:,0]-c[:,1]),10),55)
    G['covered x over 0']=hot(cov*5+np.minimum(a,4),30); G['gaps row 0 x row 1']=hot(runs(0)*6+runs(1),36); G['gaps x covered']=hot(np.minimum(runs(0)+runs(1),9)*6+cov,60)
    ug=((np.cumsum(g[:,::-1],1)[:,::-1]>0)&(g==0)); G['covered by row']=np.hstack([hot(ug[:,y].sum(1),4) for y in range(4)]); G['which column covered']=ug.any(1).astype(np.float32)
    ch=lambda i,y:np.where(c[:,i]<10,g[r,y,np.minimum(c[:,i],9)],0); G['cells over holes']=np.hstack([hot(sum(ch(i,y)<<y for y in range(5)),32) for i in range(3)])
    w=np.pad(g,((0,0),(0,0),(1,2)),constant_values=1); pat=lambda y,x:sum(w[:,y+dy,x+dx].astype(int)<<(3*dy+dx) for dy in range(2) for dx in range(3))
    G['3x2 patches row 0']=sum(hot(pat(0,x),64) for x in range(11)); G['3x2 patches row 1']=sum(hot(pat(1,x),64) for x in range(11))
    p5=np.pad(g,((0,0),(0,0),(3,4)),constant_values=1)
    for i in range(2): G['5x2 patch at hole %d'%i]=hot(sum(np.where(c[:,i]<10,p5[r,dy,np.minimum(c[:,i],9)+1+dx],0).astype(int)<<(5*dy+dx) for dy in range(2) for dx in range(5)),1024)
    G['row 0 whole']=hot((g[:,0].astype(int)<<np.arange(10)).sum(1),1024)
    G['row 1 whole']=hot((g[:,1].astype(int)<<np.arange(10)).sum(1),1024)
    return A,G
A,G=full(D); B,K=full(E); Dw=D['w'][:,None]; one=np.ones((D['n'],1),np.float32); A=np.hstack([one,A]); B=np.hstack([np.ones((E['n'],1),np.float32),B])
def sh(A,B,l2=3.):
    b=np.linalg.solve((A*Dw).T@A+l2*np.eye(A.shape[1]),(A*Dw).T@D['y']); p=B@b; e=E['y']-p; w=E['w']/E['w'].sum(); m=(w*E['y']).sum(); return 1-(w*(e-(w*e).sum())**2).sum()/(w*(E['y']-m)**2).sum(),p,e
v,p,e=sh(A,B); print('before %.1f%%'%(100*v),flush=True)
for q in np.array_split(np.argsort(p),8): print('  said about %.2f: off by %+.3f, spread %.3f'%(np.average(p[q],weights=E['w'][q]),np.average(e[q],weights=E['w'][q]),np.average(e[q]**2,weights=E['w'][q])**.5))
for k in G: print('+ %-24s %.1f%%'%(k,100*sh(np.hstack([A,G[k]]),np.hstack([B,K[k]]))[0]),flush=True)
k=list(G)[:-6]; print('+ all small ones %.1f%%'%(100*sh(np.hstack([A]+[G[i] for i in k]),np.hstack([B]+[K[i] for i in k]))[0]))
