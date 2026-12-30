"""early_start.py LEAVE_DIR   The model's gain of 5 s over 10 s, and of other lines, from the start of the stored games instead of one point. After the fact."""
import sys,numpy as np
sys.path.insert(0,sys.argv[1]); import rule
from math import erf
rule.H=.1; rule.x=np.arange(700)*.1+145; rule.S0,rule.S1=.655**.5,.2073**.5; x=rule.x
def run(T,fl,m,sd,shift=0,resolve=None):
    if resolve: rule.MEAN=resolve
    cut=np.array(rule.solve(T,fl)[2])+shift; rule.MEAN=183.1; cut[cut>=213]=1e9
    s=rule.S1*(100/T)**.5; w=np.arange(-int(5*s/.1),int(5*s/.1)+1)*.1; k=np.exp(-w*w/2/s/s); k/=k.sum()
    p=np.exp(-(x-m)**2/2/sd**2) if sd else (abs(x-m)<.05)*1.; p/=p.sum(); t=max(fl,2.)
    for n in range(T):
        p=p*(x<=cut[n]+1e-9); t+=p.sum()*(.25-max(0.,min(.25,fl-2-n*.25))); p=np.convolve(p,k,'same')
    return (p*np.array([.5*(1+erf((T+.5-g)/rule.S0/2**.5)) for g in x])).sum(),t
for T in (165,172):
  for name,m,sd in (('as used',183.1,0),('stored start',183.36,.81)):
    a=run(T,10.,m,sd); b=run(T,5.,m,sd); print(T,name,'10 s: %.2f s a try; 5 s: %.2f s a try; 5 s over 10 s x%.3f'%(a[1],b[1],b[0]/b[1]/(a[0]/a[1])))
  b=run(T,5.,183.36,.81); print('  other lines from the stored start:',{d:round(float((lambda r:r[0]/r[1])(run(T,5.,183.36,.81,d))/(b[0]/b[1])),3) for d in (-.6,-.3,-.1,.1,.3,.6)},'solved anew for 183.36: x%.3f'%((lambda r:r[0]/r[1])(run(T,5.,183.36,.81,0,183.36))/(b[0]/b[1])))
