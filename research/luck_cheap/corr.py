import glob,numpy as np
def rd(p): return {tuple(l.split('\t')[:2]):[np.array(x.split(','),float) for x in l.rstrip('\n').split('\t')[2:]] for f in sorted(glob.glob(p+'.[0-3]')) for l in open(f)}
W={tuple(l.split('\t')[:2]):[float(x.split(',')[3]) for x in l.split('\t')[2].split(';')] for l in open('../cheap/b200.tsv')}
U,C=rd('us'),rd('ch'); print(len(U),len(C))
rows=[]
for k in U:
    for i in range(1,len(U[k])):
        x=U[k][i]-U[k][0]; y=C[k][i]-C[k][0]
        if abs(x).max()>12 or abs(y).max()>12: continue
        w=W[k][i]; rows.append((int(w>=.1)+int(w>=.4),x.var(ddof=1),y.var(ddof=1),np.cov(x,y)[0,1],x.mean(),y.mean()))
r=np.array(rows)
for c in (0,1,2,None):
    q=r if c is None else r[r[:,0]==c]; vx,vy,cv=q[:,1].mean(),q[:,2].mean(),q[:,3].mean(); rho=cv/(vx*vy)**.5
    f=lambda c:(max(1-rho**2,0)**.5+(rho**2*c)**.5)**2
    print(c,len(q),'one-future var usual %.3f cheap %.3f, corr %.2f; best share of the time for the same precision at cost ratio 1/15 %.2f, 1/10 %.2f'%(vx,vy,rho,f(1/15),f(1/10)), 'means corr %.2f'%np.corrcoef(q[:,4],q[:,5])[0,1])
