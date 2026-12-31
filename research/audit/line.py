# When should Luck think slowly? Same walk as dp.py plus a second action: slow = expected count drifts by -d a lock, and a slow lock takes `sec` instead of 1/PPS.
import numpy as np
from math import erf
h=.1; x=np.arange(140,216,h); S0,S1,mean=.65,.4568,183.1; z=abs(x-mean).argmin()
def run(T,floor,sec,d,line=None,leave=True,pps=4.,start=2.,lam=None):
    s=S1*(100/T)**.5; j=np.arange(-int(5*s/h),int(5*s/h)+1)
    def K(m): k=np.exp(-(j*h-m)**2/2/s**2); return k/k.sum()
    p=len(j)//2; kf,ks=K(0),K(-d); E=lambda v,k: np.convolve(np.pad(v,p,mode='edge'),k[::-1],'valid')
    fin=np.array([.5*(1+erf((T+.5-g)/S0/2**.5)) for g in x]); L=0. if lam is None else lam
    for _ in range(40):
        P,D=fin.copy(),np.zeros_like(x); cut=[]
        for n in range(T-1,-1,-1):
            dt=max(start+(n+1)/pps,floor)-max(start+n/pps,floor); Pf,Df=E(P,kf),E(D,kf)+dt
            if n<T-int(18*T/100): 
                Ps,Ds=E(P,ks),E(D,ks)+dt+sec-1/pps; slow=(x<=line) if line else (Ps-L*Ds>Pf-L*Df)
                Pf,Df=np.where(slow,Ps,Pf),np.where(slow,Ds,Df); cut.append((n,x[slow].max() if slow.any() else 0))
            go=(Pf-L*Df>=0)|(not leave); P,D=Pf*go,Df*go
        new=P[z]/(D[z]+max(floor,start))
        if abs(new-L)<1e-6*new: break
        L=new
    return new,P[z],cut[::-1]
for T,want in ((165,1.47),(156,1.84)):
    base=run(T,5,.25,0.,line=1,leave=False)[1]; lo,hi=0.,.1
    for _ in range(18):
        m=(lo+hi)/2; lo,hi=(m,hi) if run(T,5,1.,m,line=177,leave=False)[1]/base<want else (lo,m)
    d=lo
    for floor in (10,5):
        for sec in (.6,.9):
            none=run(T,floor,.25,0.,line=1)[0]; f={l:run(T,floor,sec,d,line=l)[0]/none for l in (171,173,175,177,179,181)}; o=run(T,floor,sec,d); c=dict(o[2])
            print(f'T {T} drift {d:.4f} gap {floor} s, slow lock {sec} s: '+' '.join(f'line {l}: x{v:.2f}' for l,v in f.items())+f' | best curve x{o[0]/none:.2f}, its line at lock 20/60/100/120: '+'/'.join(f'{c.get(n,0):.0f}' for n in (20,60,100,120)))
