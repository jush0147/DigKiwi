import numpy as np
rng=np.random.default_rng(5)
for g in (1.0,.8,.5,.3,.15):
    k=(4.4/g)**2; M=int(30*k); t=np.arange(1,M+1); r=(-2*np.log(.05)+np.log(-2*np.log(.05))+1)/300
    b=np.sqrt(2*(t*r+1)/(t*t*r)*np.log(np.sqrt(t*r+1)/.05))
    n=4000 if M<15000 else 2000; out=[]
    for _ in range(n//100):
        x=rng.standard_normal((100,M),dtype=np.float32)*4.4+g; c=np.cumsum(x,1,dtype=float)/t; v=np.sqrt((np.cumsum(x*x,1,dtype=float)/t-c*c)*t/np.maximum(t-1,1))
        h=(np.abs(c)>v*b)[:,49:]; out.append(np.where(h.any(1),h.argmax(1)+50,np.inf))
    s=np.sort(np.concatenate(out)); f=((1.96+1.2816)**2)
    print(f'gap {g}: n {n} med {s[n//2]/k:.2f} q90 {s[int(.9*n)]/k:.2f} q90 pairs {s[int(.9*n)]:.0f}; P(<=15k) {np.mean(s<=15*k):.1%} 16k {np.mean(s<=16*k):.1%} 18k {np.mean(s<=18*k):.1%} 20k {np.mean(s<=20*k):.1%}',flush=True)
