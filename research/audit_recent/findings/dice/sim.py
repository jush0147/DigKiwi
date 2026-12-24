"""Same boards, 64 dice seeds, each restarted per game. python3 -I sim.py g"""
import glob,sys,numpy as np
from scipy import stats
S=[80,60,40,20,10,1]; T=[]; gl=[]
for f in sorted(glob.glob(sys.argv[1]+'/*.txt')):
    L=[l.strip().split(',') for l in open(f)]
    if not L or L[-1][0]!='G': continue
    t=np.zeros((64,6))
    for r in L:
        if r[0]=='R': t[:,next(i for i,s in enumerate(S) if int(r[3])>=s)]+=np.array(r[5:],float)
    T.append(t); gl.append(int(L[-1][2]))
T=np.array(T); G=len(T); T=np.concatenate([T,T.sum(2,keepdims=True)],2); print(G,'games, mean locks',np.mean(gl))
m=T.mean(1); print('all-dice mean by stage',m.mean(0).round(3),'t',(m.mean(0)/(m.std(0,ddof=1)/G**.5)).round(1),'(judge bias test)')
for s in range(7):
    X=T[:,:,s]; c=X-X.mean(1,keepdims=True); d=c.mean(0); res=c-d
    ms=(res**2).sum()/((G-1)*63); msb=G*(d**2).sum()/63; F=msb/ms; sv=max(0,(msb-ms)/G)
    boot=[]
    rng=np.random.default_rng(s)
    for _ in range(500):
        b=c[rng.integers(G,size=G)]; e=b.mean(0); q=((b-e)**2).sum()/((G-1)*63); boot.append((G*(e**2).sum()/63-q)/G)
    se3=X.std(0,ddof=1).mean()/3000**.5
    print('stage',S[s] if s<6 else 'total',f'F {F:.2f} p {stats.f.sf(F,63,63*(G-1)):.1e}; between-dice sd {sv**.5:.4f}; sampling se at 3000 games {se3:.4f}; dice 1 offset {d[0]:+.3f} se {(c[:,0].std(ddof=1)/G**.5):.3f}')
