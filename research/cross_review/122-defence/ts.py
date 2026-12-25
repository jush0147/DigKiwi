import numpy as np
rng=np.random.default_rng(6)
for g in (.5,.3,.15):
    k=(4.4/g)**2; M=int(30*k); t=np.arange(1,M+1); L=-2*np.log(.05)+np.log(-2*np.log(.05))+1; ts=(300,1000,int(10*k)); o={x:[] for x in ts}
    for _ in range(20):
        c=np.cumsum(rng.standard_normal((100,M))+g/4.4,1)/t
        for x in ts:
            r=L/x; h=(np.abs(c)>np.sqrt(2*(t*r+1)/(t*t*r)*np.log(np.sqrt(t*r+1)/.05)))[:,49:]; o[x].append(np.where(h.any(1),h.argmax(1)+50,np.inf))
    for x in ts: s=np.sort(np.concatenate(o[x])); print(g,'t*',x,f'med {s[1000]/k:.1f} q90 {s[1800]/k:.1f} P(<=15k) {np.mean(s<=15*k):.1%}')
