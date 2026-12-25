import subprocess as s,numpy as np,re
def L(c,pat):
    fs=[f for f in s.check_output(['git','ls-tree','-r','--name-only',c],text=True).split() if re.search(pat,f)]
    return np.array([[float(v) for v in s.check_output(['git','show',c+':'+f],text=True).split(',')] for f in fs])
x=L('db904474',r'research/rare/plain/C/\d+\.txt$')[:,23];y=L('a369c47a',r'research/batch/results/tilt-.*/\d{5}-0\.txt$')[:,25]
nx,ny=x/x.mean(),y/y.mean();print(len(x),len(y),y.mean()/x.mean(),np.sort(nx)[-3:],np.sort(ny)[-3:],'no top in 16',(39/40)**16,(55/56)**16)
g=np.random.default_rng(1);B=lambda v,k:v[g.integers(len(v),size=(k,len(v)))].mean(1)
o=B(y,100000)/B(x,100000)
for n,a,b in(('own',nx,ny),('plain gets one top as rare 1/40',np.r_[np.tile(nx,39),[ny.max()]*16],ny),('narrow both',ny,ny)):
    a=a/a.mean();u=[]
    for _ in range(3000):
        p,q=g.choice(a,16),g.choice(b,40);u.append((B(q,600)<=B(p,600)).mean())
    u=np.array(u);print(n,'false',(u<.025).mean(),'lower',np.quantile(o,np.quantile(u,.025)))
