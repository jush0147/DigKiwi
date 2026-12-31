from load import *
import sys
def price(c,h): return -np.log(np.mean(np.exp(-h*(c-c.mean()))))/h+c.mean() if h else c.mean()
D={'212':([x for x in exam212()],3206),'lucky':([x for x in lucky()],6456)}
import re
allseeds={'212':None,'lucky':None}
def prep(it,h):
    out=[]
    for k,o,v,p in it:
        if len(p)<2: continue
        K=kinds(o,v)[:len(p)]; n=[min(len(p[0]),len(x)) for x in p]
        gain=np.array([price(p[0][:m],h)-price(x[:m],h) for x,m in zip(p,n)])
        out.append((k[0],o['garbage_rows'],np.array([v[i][3] for i in range(len(p))]),np.array([x=='put' for x in K]),np.array([x=='dig' for x in K]),gain))
    return out
def ev(P,N,bonus):
    s=np.unique([x[0] for x in P],return_inverse=True)[1]; n=s.max()+1; g=np.zeros(len(P)); ch=0
    for i,(k,gr,w,put,dig,gain) in enumerate(P):
        j=int(np.argmin(w-bonus[gr]*put)); g[i]=gain[j]; ch+=j!=int(np.argmin(w))
        g[i]-=gain[int(np.argmin(w))]
    a=np.bincount(s,g,n)*100/.535; w=np.random.default_rng(1).multinomial(n,np.ones(n)/n,8000); per=N/n
    return ch,a.sum()/N,*np.percentile((w@a)/(per*w.sum(1)),[2.5,97.5])
for h in (0,1.35):
    P={a:prep(D[a][0],h) for a in D}
    print('T',h)
    for a in D:
        for b in (.03,.05,.08,.12,.2):
            bon={g:b*{3:1,4:1,5:1,6:.6,7:.3}.get(g,0) for g in range(0,10)}
            lin={g:b*(9-g)/5 for g in range(0,10)}
            print(' %-6s bonus %.2f: steps changed %d of %d, %+.3f%% [%+.3f,%+.3f] | bonus x hidden rows/5: changed %d, %+.3f%% [%+.3f,%+.3f]'%(a,b,ev(P[a],D[a][1],bon)[0],D[a][1],*ev(P[a],D[a][1],bon)[1:],*ev(P[a],D[a][1],lin)))
