# 涵蓋率：上界低於真值的比率（登記的 98.3% 百分位重抽 與 log-delta），母體用對數常態
import csv,numpy as np
from scipy import stats
D='/tmp/claude-0/s/894924487635/scratchpad/audit/114/research/rare/tilt/'
q={k:np.array([float(r[-1]) for r in csv.reader(open(D+f'tail-{k}.csv'))]) for k in(0,2)}
g=np.random.default_rng(5);W=[g.multinomial(40,[1/40]*40,3000)/40 for _ in(0,1)];t=stats.t.ppf(1-.05/6,39)
sl={k:np.log(v[v>0]).std(ddof=1) for k,v in q.items()};sc={k:np.sqrt(np.log(1+v.var(ddof=1)/v.mean()**2)) for k,v in q.items()}
for n,s in(('log sd',sl),('CV',sc)):
    a=b=c=d=0;R=4000
    for _ in range(R):
        x=np.exp(g.normal(-s[2]**2/2,s[2],40));y=np.exp(g.normal(-s[0]**2/2,s[0],40))
        lo,u=np.percentile((W[0]@x)/(W[1]@y),[.05/6*100,100-.05/6*100]);a+=u<1;c+=lo>1
        e=t*np.sqrt(x.var()/39/x.mean()**2+y.var()/39/y.mean()**2);r=x.mean()/y.mean();b+=r*np.exp(e)<1;d+=r*np.exp(-e)>1
    print(n,'sigma θ0 %.2f θ2 %.2f'%(s[0],s[2]),'上界太低: 重抽 %.4f delta %.4f；下界太高: 重抽 %.4f delta %.4f（名目 .0083）'%(a/R,b/R,c/R,d/R))
for seed in range(6):
    h=np.random.default_rng(seed);r=[q[2][h.integers(40,size=40)].mean()/q[0][h.integers(40,size=40)].mean() for _ in range(10000)];r=np.array(r);print('重抽種子',seed,np.percentile(r,[.8333,99.1667]).round(2),'P*(比>3) %.4f'%(r>3).mean())
