exec(open('../out138/b.py').read().split("Pfull=np")[0])
Pfull=np.vstack([P,Pn]);Nf=np.vstack([N,No]);rng=np.random.default_rng(9)
def bt(X,B=40000):return X[rng.integers(0,len(X),(B,len(X)))].mean(1)
q=lambda x:np.round(np.nanpercentile(x,[2.5,50,97.5]),2)
sh=lambda p:.86*np.log(p[...,i(161)]/p[...,i(158)])/3
np.seterr(all='ignore')
for nm,A,B in(('new',P,N),('comb',Pfull,Nf)):
    a,b=A.mean(0),B.mean(0);da,db=bt(A),bt(B)
    print(nm,'smooth shift',np.exp(sh(a)))
    for t in(158,159,160):
        f=lambda p,n:n[...,i(t)]/p[...,i(t)]/np.exp(sh(p));print(t,round(f(a,b),2),q(f(da,db)))
    for t in (159,160): # shift .62 (lower) and 1.09
        for d in(.621,.856,1.09):
            f=lambda p,n:n[...,i(t)]/p[...,i(t)]/(p[...,i(t+1)]/p[...,i(t)])**d;print('  shift',d,t,round(f(a,b),2),q(f(da,db)))
    # implied shift in pieces
    for t in(158,159,160):
        f=lambda p,n:np.log(n[...,i(t)]/p[...,i(t)])/np.log(p[...,i(t+1)]/p[...,i(t)]);print('  implied shift',t,round(f(a,b),2),q(f(da,db)))
# permutation-ish studentised log-ratio null for R160: shift narrow
x,y=P[:,i(160)],N[:,i(160)]
for y0,x0,l in((N[:,i(160)],P[:,i(160)],'160'),(N[:,i(159)],P[:,i(159)],'159')):
    z=np.concatenate([x0,y0]);obs=y0.mean()/x0.mean();r=[]
    for _ in range(50000):
        w=rng.permutation(z);r.append(w[24:].mean()/w[:24].mean())
    r=np.array(r);print('perm',l,'two-sided p',2*min((r>=obs).mean(),(r<=obs).mean()))
