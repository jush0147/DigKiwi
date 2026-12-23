"""Are the numbers that answer "how hard is this board now" enough once more pieces come?
closed.py NAME BOARDS QUESTIONS   reads NAME.log.says and NAME.log.K, the best plans with K more pieces known."""
import sys, os, numpy as np
f,B,Q=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); cut=B*3//4; g=np.random.default_rng(1); mix=g.permutation(Q); a,b=mix[:Q//2],mix[Q//2:]
def table(k):
    v=np.fromfile(f+('.log.says' if k==0 else f'.log.{k}'),'<f4').reshape(B,Q).astype(float); v=np.minimum(v,np.percentile(v,99.5)); return v-v[:cut].mean(0)
def place(T,n):  # the first n directions of a table, and where every board stands, read from half the questions
    W=np.linalg.svd(T[:cut],full_matrices=False)[2][:n].T; return W,np.linalg.solve(W[a].T@W[a]+1e-6*np.eye(n),W[a].T@T[:,a].T).T
M={k:table(k) for k in (0,1,2,4,6) if k==0 or os.path.exists(f'{f}.log.{k}')}
N=(1,5,10,20,40,80); print('share explained on new boards and new questions, by numbers kept per board'); print('pieces known  spread   '+''.join(f'{n:>8d}' for n in N))
for k,T in M.items():
    base=(T[cut:][:,b]**2).mean(); r=[]
    for n in N: W,x=place(T,n); r.append(1-((T[cut:][:,b]-x[cut:]@W[b].T)**2).mean()/base)
    print(f'its own numbers  {k}  {base:.3f}  '+''.join(f'{v:8.1%}' for v in r))
for k,T in M.items():
    if not k: continue
    base=(T[cut:][:,b]**2).mean(); r=[]
    for n in N:
        x=place(M[0],n)[1]; s=x[:cut].std(0)+1e-9; z=x/s
        if n<=20: iu=np.triu_indices(n); z=np.c_[z,(z[:,:,None]*z[:,None,:])[:,iu[0],iu[1]]]  # numbers and their products
        best=None
        for l in (1,10,100,1000):
            t=cut*4//5; C=lambda q:np.linalg.solve(z[:q].T@z[:q]+l*np.eye(z.shape[1]),z[:q].T@T[:q][:,b]); e=((T[t:cut][:,b]-z[t:cut]@C(t))**2).mean()
            if best is None or e<best[0]: best=(e,l)
        l=best[1]; r.append(1-((T[cut:][:,b]-z[cut:]@C(cut))**2).mean()/base)
    print(f"today's numbers  {k}  {base:.3f}  "+''.join(f'{v:8.1%}' for v in r))
