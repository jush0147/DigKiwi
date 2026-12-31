# Own solver: expected final count as a driftless Gaussian walk on a grid; renewal reward by Dinkelbach steps. Constants as published in #330 (MEAN, S0, S1).
import numpy as np
from math import erf
def solve(T,floor,pps,start=2.,mean=183.1,S0=.65,S1=.4568,h=.1):
    x=np.arange(140,216,h); s=S1*(100/T)**.5; j=np.arange(-int(5*s/h),int(5*s/h)+1); k=np.exp(-(j*h)**2/2/s**2); k/=k.sum(); p=len(j)//2
    E=lambda v: np.convolve(np.pad(v,p,mode='edge'),k,'valid'); fin=np.array([.5*(1+erf((T+.5-g)/S0/2**.5)) for g in x]); z=abs(x-mean).argmin(); lam=0.
    for _ in range(60):
        P,D=fin.copy(),np.zeros_like(x); first=None
        for n in range(T-1,-1,-1):
            dt=max(start+(n+1)/pps,floor)-max(start+n/pps,floor); P,D=E(P),E(D)+dt; go=P-lam*D>=0; P,D=P*go,D*go
            if not go.all() and x[~go].min()<215: first=n
        new=P[z]/(D[z]+max(floor,start))
        if abs(new-lam)<1e-6*new: break
        lam=new
    return new,D[z]+max(floor,start),P[z]/fin.size if 0 else P[z],first
if __name__=='__main__':
    for T in (165,160,156):
        b=solve(T,10,4)[0]; print(f'target {T}:', ' | '.join(f'gap {g}s {v} PPS x{r/b:.2f} ({t:.1f}s)' for g in (10,5) for v in (4,6,8) for r,t,_,_ in [solve(T,g,v)]))
