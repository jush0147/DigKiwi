import sys, numpy as np
W='/tmp/claude-0/s/350832206963/scratchpad/arena/'; name=sys.argv[1]; rng=np.random.default_rng(3)
B={}
for l in open(W+name+'-boards.csv'):
    v=l.strip().split(',')
    if len(v)==37: B[v[0],v[1]]=[float(x) for x in v[2:]]
R=[];K=[]
for l in open(W+name+'.csv'):
    v=l.strip().split(',')
    if len(v)==52 and (v[0],v[1]) in B: b=B[v[0],v[1]]; assert abs(b[0]-float(v[2]))<1e-3; R.append(b+[float(v[-2]),float(v[-1])]); K.append((int(v[0]),int(v[1])))
R=np.array(R); K=np.array(K); g=R[:,-2:].mean(1); gap=R[:,0]; w2=R[:,17:25]; w1=R[:,25:33]; n=len(g); print(n,'duels; ends of its own: first',(w1<9).sum(1).mean().round(1),'second',(w2<9).sum(1).mean().round(1))
fold=(K[:,0]*5+K[:,1]//400)%10; top=np.cov(R[:,-2],R[:,-1])[0,1]
def soft(w,T): return -T*np.log(np.where(w<9,np.exp(-w/T),0).sum(1))
def cv(x):
    q=np.zeros(n); x=np.c_[x,np.ones(n)]
    for k in range(10): a=fold!=k; q[~a]=x[~a]@np.linalg.lstsq(x[a],g[a],rcond=None)[0]
    return q
def say(name,x):
    q=cv(x); m=(g*(q>0)); b=m[rng.integers(0,n,(2000,n))].mean(1); r=(g.var()-((g-q)**2).mean())/top
    print(f'{name:44} explains {r:.3f} of what is there; changes {(q>0).mean():.3f}; wins {m.mean():+.4f} [{np.percentile(b,2.5):+.4f}, {np.percentile(b,97.5):+.4f}]; weights',np.linalg.lstsq(np.c_[x,np.ones(n)],g,rcond=None)[0].round(2)[:4])
say('gap',gap[:,None]); say('gap, rows dug',R[:,:2])
for T in (.05,.1,.2,.3,.5,1): say(f'gap, how many ways at {T}',np.c_[gap,soft(w2,T)-w2[:,0]-(soft(w1,T)-w1[:,0])])
say('gap, second best end of each',np.c_[gap,np.minimum(w2[:,1]-w2[:,0],2),np.minimum(w1[:,1],2)])
