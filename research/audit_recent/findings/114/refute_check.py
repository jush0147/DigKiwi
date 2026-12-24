# 獨立重算：排列檢定、log-delta、studentized bootstrap、涵蓋率
import csv,numpy as np
from scipy import stats
D='/tmp/claude-0/s/894924487635/scratchpad/audit/114/research/rare/tilt/'
q={k:np.array([[float(v) for v in r[5:]] for r in sorted(csv.reader(open(D+f'tail-{k}.csv')),key=lambda r:int(r[0]))]) for k in(0,1,2,4)}
print(q[0].shape)
g=np.random.default_rng(114);B=20000;C=[.95,1-.05/3]
W=[g.multinomial(40,[1/40]*40,B)/40 for _ in(0,1)]
def boot(x,y):
    a=W[0]@x;b=W[1]@y;l=np.log(a/b);o=np.log(x.mean()/y.mean())
    f=lambda w,v,m:((w@(v*v))-m*m)/39/m**2
    se=np.sqrt(f(W[0],x,a)+f(W[1],y,b)); s0=np.sqrt(x.var()/39/x.mean()**2+y.var()/39/y.mean()**2)
    t=(l-o)/se; out=[np.exp(o)]
    for c in C:
        p=[(1-c)/2*100,(1+c)/2*100]
        out+=[np.exp(np.percentile(l,p)).round(2),np.exp(o-s0*np.percentile(t,p)[::-1]).round(2),np.exp(o+s0*stats.t.ppf((1+c)/2,39)*np.array([-1,1])).round(2)]
    # 排列檢定（studentized log ratio，雙邊）
    z=np.r_[x,y];n=0;R=20000
    P=np.argsort(g.random((R,80)),1);X=z[P[:,:40]];Y=z[P[:,40:]]
    T=np.log(X.mean(1)/Y.mean(1))/np.sqrt(X.var(1)/39/X.mean(1)**2+Y.var(1)/39/Y.mean(1)**2)
    out.append((abs(T)>=abs(o/s0)).mean()); return out
for t in range(158,162):
    i=t-141
    for a,b in((1,0),(2,0),(4,0),(4,1),(4,2)):
        r=boot(q[a][:,i],q[b][:,i]);print(t,f'θ{a}/θ{b} {r[0]:.2f}','95 pct/stud/delta',*r[1:4],'98.3',*r[4:7],'perm p %.4f'%r[7])
    pool=(q[0][:,i]+q[1][:,i]+q[2][:,i])/3
    r=boot(q[4][:,i],pool);print(t,'θ4/平均(θ0,1,2)',r)
