exec(open('my.py').read().split("for k in (0,1):")[0])
from math import log,exp
def z(k): 
    r=st(range(4),k),st(range(4,8),k); return r[0][0],r[0][1],r[1][0],r[1][1]
for k in (1,0):
  m1,v1,m2,v2=z(k);w=z(0)
  M=(m1+m2)/2
  print('=====',(10,20)[k])
  print('kurt-ish cross E[m1^2 m2^2]/E[m1m2]^2',np.mean(m1**2*m2**2)/np.mean(m1*m2)**2,'v',np.mean(v1**2*v2**2)/np.mean(v1*v2)**2,'top 5% share of v1v2',np.sort(v1*v2)[-25:].sum()/np.sum(v1*v2))
  print('first choice is wilder',np.mean(v1>0),'first is better mean(half1)',np.mean(m1>0))
  for t in (2.1,2.9):
    T=log(t);a,b=T/.54,T*T/2/.54**2
    s=np.sign(v1);q=np.sign(m1);S2=a*m2+b*v2
    print(t,'WILD vs FIRST: mean',ci(lambda i:((s-1)/2*m2)[i].mean()),'odds',ci(lambda i:exp(G*((s-1)/2*S2)[i].mean())))
    sw=s<0;print('   switched',sw.mean(),'mean cost when switching',-m2[sw].mean(),'var gain',-v2[sw].mean())
    print('   WILD vs MEANPICK: mean',ci(lambda i:((s-q)/2*m2)[i].mean()),'odds',ci(lambda i:exp(G*((s-q)/2*S2)[i].mean())))
    print('   MEANPICK vs FIRST odds',ci(lambda i:exp(G*((q-1)/2*S2)[i].mean())))
    print('   BOTH vs FIRST odds',ci(lambda i:exp(G*((np.sign(a*m1+b*v1)-1)/2*S2)[i].mean())))
    # shrinkage, cross-fit across seeds: regress half2 on half1, leave one seed out
    def fit(use):
        out=np.zeros(N)
        for x,y in (((m1,v1,w[0],w[1]),(m2,v2)),((m2,v2,w[2],w[3]),(m1,v1))):
            Z=np.stack(x[:2] if use==2 else x,1)
            for sd in seeds:
                tr=seed!=sd;te=~tr
                f=lambda Zz,yy:Zz[te]@np.linalg.lstsq(Zz[tr],yy[tr],rcond=None)[0]
                mh=f(Z[:,:1] if use==2 else Z[:,[0,2]],y[0]); sh=f(Z,a*y[0]+b*y[1])
                out[te]+=(np.sign(sh)-np.sign(mh))/2*(a*y[0]+b*y[1])[te]/2
        return out
    for u in (2,4):
        g=fit(u);print('   shrunk, cross-fit, predictors',u,ci(lambda i:exp(G*g[i].mean())))
# known: perfect-info by simulation from noise-shrunk heavy tails skipped
