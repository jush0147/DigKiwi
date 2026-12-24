import subprocess as sp, json, numpy as np, itertools, csv, io
R='/home/user/digkiwi'
def git(*a): return sp.run(['git','-C',R,*a],capture_output=True,text=True,check=True).stdout
def tree(c,p): return git('ls-tree','-r','--name-only',c,p).split()
rng=np.random.default_rng(11)
def ci(f,n,B=1500):
    v=[f(rng.integers(0,n,n)) for _ in range(B)]; return '[%.2f, %.2f]'%tuple(np.percentile(v,(2.5,97.5)))
r=lambda a,b:np.corrcoef(a,b)[0,1]
def arms(c,d,names):
    T=tree(c,d); out={}
    for n in names:
        m={}
        for f in T:
            t=f[len(d)+1:]
            if t.startswith(n+'-') and t[len(n)+1:].split('.')[0].split('/')[0].isdigit():
                for l in git('show',f'{c}:{f}').splitlines():
                    v=l.split(','); m[v[0]]=[float(x) for x in v[1:]]
        out[n]=m
    s=sorted(set.intersection(*[set(m) for m in out.values()])); return s,{n:np.array([m[i] for i in s]) for n,m in out.items()}
for lab,c,d,N in (('#109','9e95b98696','research/leaf/results',['plain','narrow','residual','more']),('#113','58e545d0','research/dense_leaf/results',['plain','narrow','dense'])):
    s,X=arms(c,d,N); n=len(s); print(lab,n,{k:round(v[:,0].mean(),2) for k,v in X.items()})
    P=np.stack([X[k][:,0] for k in N]); C=np.cov(P); k=len(N); share=(C.sum()-np.trace(C))/(k*(k-1))/(np.trace(C)/k); print(' ICC-type share %.3f'%share)
    for a,b in itertools.combinations(N,2):
        x,y=X[a],X[b]; p,q=x[:,0],y[:,0]
        same=[(np.abs(x[:,3:3+2*j]-y[:,3:3+2*j])<.0015).all(1) for j in range(1,7)]
        st=' '.join('%d:n%d r%.2f'%(j,m.sum(),r(p[m],q[m])) if m.sum()>30 else '%d:n%d'%(j,m.sum()) for j,m in ((0,~same[0]),(1,same[0]&~same[1]),(2,same[1])))
        lx,ly=x[:,3:].sum(1),y[:,3:].sum(1)
        print(' ',a,b,'r %.3f %s'%(r(p,q),ci(lambda i:r(p[i],q[i]),n)),'| first luck bins equal ->',st,'| r luck %.2f, r score-luck %.2f'%(r(lx,ly),r(p,lx)))
        if a==N[0] and b==N[1]:
            m=~same[0]; print('   diverged in bin 1: CI',ci(lambda i:r(p[m][i],q[m][i]),m.sum()),'per-bin luck r',[round(r(x[m][:,3+j],y[m][:,3+j]),2) for j in range(12)])
s=git('show','c9a1277f:research/atlas/seeds.txt').split(); I=len(s)
F={x['seed']:x for x in csv.DictReader(io.StringIO(git('show','c9a1277f:research/atlas/results/fewest.csv')))}
W={w:np.array([float(F[i]['beam_%d'%w]) for i in s]) for w in (600,6000,60000,240000)}; best=W[240000]
A={}
for l in git('show','d30fa91420d0:research/info_horizon/results.jsonl').splitlines():
    x=json.loads(l); A.setdefault(x['arm'],{})[str(x['seed'])]=x['pieces']
V={'115 '+a:np.array([float(m[i]) for i in s]) for a,m in A.items()}
T=tree('554d63b4','research/batch/results')
G={}
for f in T:
    if '/glimpse-' in f and f.endswith('games.csv'):
        n=f.split('/glimpse-')[1].split('/')[0].rsplit('-',1)[0]
        for l in git('show','554d63b4:'+f).splitlines():
            v=l.split(',')
            if v[0].isdigit(): G.setdefault(n,{})[v[0]]=float(v[1])
for n,m in G.items():
    if set(m)==set(s): V['120 '+n]=np.array([m[i] for i in s])
L=V['115 legal']; K=V['120 k6']
f=lambda a,b:'%.3f %s'%(r(a,b),ci(lambda i:r(a[i],b[i]),I))
print('legal115 x k6',f(L,K)); print('115 legal x omni',f(L,best),'| k6 x omni',f(K,best),'| mean of two x omni',f((L+K)/2,best))
for a,b in (('115 legal','115 hole9'),('115 legal','115 hole_inf'),('115 hole9','115 hole_inf'),('120 k6','115 hole9'),('120 k6','115 hole_inf'),('120 k6d9','115 legal'),('120 k6','120 k6d9'),('120 k6d9','115 hole9')):
    if a in V and b in V: print(' ',a,'x',b,f(V[a],V[b]))
o=[v for k,v in V.items()]; print('omni reached or beaten by any other player:',int((np.min(o,0)<best).sum()),'equal',int((np.min(o,0)==best).sum()))
for w,b in W.items(): print(w,'mean %.2f'%b.mean(),{t:int((b<=t).sum()) for t in (155,156,157,158,159)})
d=W[60000]-best; print('last widening drop %.2f, better %d'%(d.mean(),(d>0).sum()))
for z in (.5,1.,2.): print('uniform shift',z,'-> share <=157 between',((best-np.floor(z))<=157).mean(),((best-np.ceil(z))<=157).mean())
