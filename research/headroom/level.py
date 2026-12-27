# level.py DIR   Can a correction be learned from how far off the word is for the lock that is played, board by board, with no second lock ever tried?
import sys,numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0] or '.'); import correct as C, words as w
B,D=C.load('main.csv','many.tsv','words.tsv','honest.tsv')
u=sorted({d[0][0] for d in D})
def ridge(X,y,s,lam=30.):
    sc=X.std(0)+1e-9; m=(X*s[:,None]).sum(0)/s.sum(); my=(y*s).sum()/s.sum(); Z=(X-m)/sc
    return np.linalg.solve((Z*s[:,None]).T@Z+lam*s.mean()*np.eye(Z.shape[1]),(Z*s[:,None]).T@(y-my))/sc
def level(D,js):
    X,y,s=[],[],[]
    for _,said,c,x in D:
        for j in js(len(said)):
            if said[j]>.6: continue
            X.append(x[j]); y.append(c[j].mean()); s.append(1/(c[j].var(ddof=1)/len(c[j])+.03))
    X,y,s=map(np.array,(X,y,s)); return ridge(X,y,s)
for seed in range(3):
    r=np.random.default_rng(seed); f={x:i%8 for i,x in enumerate(r.permutation(u))}
    for name,learn in (('gaps (as before)',C.learn),('level of the played lock only',lambda D:level(D,lambda n:[0])),('level of one lock a board at random',lambda D,q=np.random.default_rng(seed):level(D,lambda n:[q.integers(n)])),('level of every lock',lambda D:level(D,range))):
        b={q:learn([d for d in D if f[d[0][0]]!=q]) for q in range(8)}; k={id(d[3]):f[d[0][0]] for d in D}
        C.grade(B,D,lambda x:int(np.argmin(x@b[k[id(x)]])),name)
c=np.array([d[2][0].mean() for d in D]); print('spread of the played lock cost between boards',c.std(),'of the own word',np.array([d[3][0,0] for d in D]).std(),'left',(c-np.array([d[3][0,0] for d in D])).std())
