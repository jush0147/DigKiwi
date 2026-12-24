"""Check the boundary of run.py without the paper: the mixture identity, the choice of rho, and simulated crossings."""
from math import *
import numpy as np
from scipy.integrate import quad
from scipy.optimize import minimize_scalar
# exp(l S - l^2 t/2), averaged over l ~ N(0, r), is a martingale for a Gaussian walk; by Ville it passes 1/alpha with chance at most alpha
r=(-2*log(.05)+log(-2*log(.05))+1)/300
f=lambda r,t:sqrt(2*(t*r+1)/(t*t*r)*log(sqrt(t*r+1)/.05))
S,t,q=20.,150.,.01
print('mixture', quad(lambda l:exp(l*S-l*l*t/2)*exp(-l*l/2/q)/sqrt(2*pi*q),-1,1,points=[S/t])[0],'closed form',(t*q+1)**-.5*exp(S*S*q/(2*(t*q+1))))
x=f(q,t)*t; print('at the boundary the mixture is',(t*q+1)**-.5*exp(x*x*q/(2*(t*q+1))),'= 1/alpha')
print('best rho^2 at 300, numeric',exp(minimize_scalar(lambda u:f(exp(u),300),bounds=(-9,3),method='bounded').x),'closed form',r,'| radius',f(r,300),'against a single test',1.96/sqrt(300))
g=np.random.default_rng(1);T=np.arange(1,3001);R=np.array([f(r,t) for t in T]);c=0
for _ in range(20): c+=(np.abs(g.standard_normal((1000,3000)).cumsum(1)/T)[:,49:]>R[49:]).any(1).sum()
print('Gaussian walk, looks 50 to 3000, crossings',c/20000)
