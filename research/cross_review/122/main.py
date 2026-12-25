import sys; sys.path.insert(0,'/tmp/claude-0/s/041741265600/scratchpad/review/a123')
from lib import *; import itertools,time
which=sys.argv[1]
if which=='109': Y,Z=load(S+'d109/research/leaf',['plain','narrow','residual','more'])
else: Y,Z=load(S+'d113/research/dense_leaf',['plain','narrow','dense'])
g=np.random.default_rng(99); N=3000; T=np.arange(1,N+1); R=rad(T); nv=np.where(T%50==0,1.96/np.sqrt(T),1e9)
q=lambda v,f:np.sort(v)[int(f*len(v))]
def take(a,b,P): return Y[a][P],Y[b][P],Z[a][P],Z[b][P]
# brute-force prefix check
P=g.permutation(N)[None]; m,sd=live(*take('narrow','plain',P))
for t in (50,73,400,2999):
    ya,yb,za,zb=[x[0][:t] for x in take('narrow','plain',P)]; o=np.arange(t)%2; d=np.empty(t)
    for h in(0,1):
        k=o!=h; X=np.vstack([za[k]-za[k].mean(0),zb[k]-zb[k].mean(0)]); u=np.r_[ya[k]-ya[k].mean(),yb[k]-yb[k].mean()]
        w=np.linalg.lstsq(X,u,rcond=None)[0]; d[~k]=(ya-yb-(za-zb)@w)[~k]
    print('prefix only',t,m[0,t-1]-d.mean(),sd[0,t-1]-d.std(ddof=1))
for b,a in itertools.combinations(Y,2):
    m,sd=live(*take(a,b,np.arange(N)[None])); G,s=m[0,-1],sd[0,-1]
    st=[];bs=[];fp=[];nf=[];f10=[]; wrong=0
    nat=first(m,sd,R)[0]
    for _ in range(20):
        P=np.array([g.permutation(N) for _ in range(40)]); mm,ss=live(*take(a,b,P)); st.append(first(mm,ss,R))
    for _ in range(50):
        P=g.integers(N,size=(40,N)); A=take(a,b,P); mm,ss=live(*A); bs.append(first(mm,ss,R))
        fp.append(first(mm-G,ss,R)<9e9); nf.append(first(mm-G,ss,nv)<9e9); f10.append(first(mm-G,ss,R,10)<9e9)
    st=np.concatenate(st);bs=np.concatenate(bs)
    print(f'{a}-{b} gap {G:+.3f} sd {s:.2f} | perm med {q(st,.5):.0f} 90% {q(st,.9):.0f} never {np.mean(st>1e9):.1%} | bootstrap med {q(bs,.5):.0f} 90% {q(bs,.9):.0f} never {np.mean(bs>1e9):.1%} | natural seed order {nat:.0f} | FP {np.mean(fp):.1%} first look 10 {np.mean(f10):.1%} naive {np.mean(nf):.1%} | coef {q(st,.5)*(G/s)**2:.1f} fixed {10.507*(s/G)**2:.0f}',flush=True)
