"""floor_model.py     What the least time between two starts is worth, by the leaving model with the console's constants (4 PPS), for 2, 3 and 4 s to start. Afterwards, not registered."""
import numpy as np, rule
from math import erf
rule.H=.1; rule.x=np.arange(700)*.1+145; rule.S0,rule.S1=.655**.5,.2073**.5
if True:
    for st in (2.,3.,4.):
        rule.START=st
        for T in (165,160,156):
            base=None
            for fl in (10.,5.,0.):
                P,t,cut=rule.solve(T,fl); h=P/t; base=base or h; full=.5*(1+erf((T+.5-rule.MEAN)/(rule.S0**2+rule.S1**2*100)**.5/2**.5))
                print(f'start {st:.0f} s, target {T}, floor {fl:4.0f}: x{h/base:.2f}; {t:4.1f} s a try, {3600/t:4.0f} starts/h; keeps {P/full:.0%}; first cut at lock {next(i for i,c in enumerate(cut) if c<214)}; line at 8/12/16/20/24/32: '+' '.join(f'{cut[n]:.1f}' for n in (8,12,16,20,24,32)),flush=True)
