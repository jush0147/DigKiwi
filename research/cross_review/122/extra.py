import sys; sys.path.insert(0,'/tmp/claude-0/s/041741265600/scratchpad/review/a123')
from lib import *
g=np.random.default_rng(11); Y,Z=load(S+'d109/research/leaf',['plain','narrow','residual','more']); N=3000; R=rad(np.arange(1,N+1))
for a,b,K in (('more','narrow',150),('narrow','plain',50),('more','residual',50)):
    v=[];w=[]
    for _ in range(K):
        P=np.array([g.permutation(N) for _ in range(40)]); m,s=live(Y[a][P],Y[b][P],Z[a][P],Z[b][P]); f=first(m,s,R); v.append(f); ok=f<9e9
        w.append(m[np.arange(40)[ok],f[ok].astype(int)-1])
    v=np.concatenate(v);w=np.concatenate(w); meds=[np.median(g.choice(v,400)) for _ in range(500)]
    print(a,b,len(v),'median',np.median(v),'sd of a 400-replay median',round(np.std(meds),1),'90%',np.quantile(v,.9),'<=300',np.mean(v<=300),'gap at stop',w.mean(),'P(400-replay median<300)',np.mean(np.array(meds)<300))
e=np.random.default_rng(12)
for dl in (.5/4.4,.3/4.4,.15/4.4):
    n=int(15/dl**2);RR=rad(np.arange(1,n+1));v=np.concatenate([first(*run(e.standard_normal((50,n))+dl),RR) for _ in range(40)]);print('cap 15x: gap/sd',round(dl,3),'n',n,'stopped',np.mean(v<9e9))
# gap uncertainty of the 0.29 comparison
print('0.29 +- 1.96*4.37/sqrt(3000) =',1.96*4.37/3000**.5,'-> median range',[round(7.6*(4.37/x)**2) for x in (.29+.156,.29-.156)])
