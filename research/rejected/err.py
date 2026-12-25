from nets import *
import os
E='/home/user/digkiwi-batch/research/batch/results/errors-0/errors.csv'
Y,B=data(E,'err11-boards.csv.gz'); n=len(Y); print(n,'decisions'); F=B.reshape(-1,8); X=feats(F); XM=feats(F,True)
old=load(R+'nn-1024-256-64/net.bin'); d0=run(old,X).reshape(n,4); tab=Y[:,:,0]-d0; h=(Y[:,:,-2],Y[:,:,-1]); rng=np.random.default_rng(1); I=rng.integers(0,n,(1000,n))
P=list(itertools.combinations(range(4),2)); pr=lambda a:np.stack([a[:,i]-a[:,j] for i,j in P],1); p1,p2=pr(h[0]),pr(h[1]); print('true spread^2 of a board',(p1*p2).mean()/2)
def show(name,v):
    d=pr(v); e=((d-p1)*(d-p2)).mean(1)/2; m=e[I].mean(1); s=(d*(p1+p2)/2).sum()/(d*d).sum(); st=((s*d-p1)*(s*d-p2)).mean()/2
    print(f'{name:34} {e.mean():.4f} [{np.percentile(m,2.5):.4f},{np.percentile(m,97.5):.4f}] slope {s:.3f} stretched {st:.4f}',flush=True); return e
base=show('dense',Y[:,:,0]); show('tables alone',tab)
out={}
for q in sorted(os.listdir(R)):
    f=R+q+'/net.bin'
    if os.path.exists(f) and open(f,'rb').read(4)==b'DENS':
        L=load(f); out[q]=run(L,X).reshape(n,4)
        # networks trained without the tables stand alone (flux only): not comparable here
        if 'none' in q: continue
        show(q,tab+out[q])
T=[out[f'teach-fit-{g}-{k}'] for g in (16,64) for k in (1,2,3)]
show('mean of six',tab+np.mean(T,0)); show('mean of S16',tab+np.mean(T[:3],0)); show('mean of S64',tab+np.mean(T[3:],0))
np.savez('err.npz',tab=tab,Y=Y,B=B,**{k.replace('-','_'):v for k,v in out.items()})
