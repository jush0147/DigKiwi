import json,glob,numpy as np
S='WORK/';D=S+'audit/95/research/restart_value/';rng=np.random.default_rng(1)
rd=lambda f:[json.loads(l) for l in open(f)]
Y=[rd(f) for f in sorted(glob.glob(D+'results/systems/*'))]
T=sum([rd(f) for f in sorted(glob.glob(D+'results/games/test-*'))],[])
P=lambda t:np.array([sum(x['mass'] for x in r if x['locks']<=t) for r in Y])
X={k:np.loadtxt(S+f'refute/95/tilt/tail-{k}.csv',delimiter=',') for k in(0,1,2,4)}
q={k:v[:,-21:] for k,v in X.items()}   # thresholds 141..161
th=lambda k,t:q[k][:,t-141]
ci=lambda x:np.percentile(x,[2.5,97.5]).round(3)
bm=lambda v,n=20000:v[rng.integers(len(v),size=(n,len(v)))].mean(1)
print('shapes',{k:v.shape for k,v in X.items()})
print('A. within-policy slope, #95 16 systems')
for a,b in((161,162),(161,163),(161,166),(159,161),(159,166)):
    i=rng.integers(16,size=(20000,16));A,B=P(a),P(b);r=(B[i].mean(1)/np.maximum(A[i].mean(1),1e-30))**(1/(b-a))
    print(a,b,round((B.mean()/A.mean())**(1/(b-a)),2),ci(r))
print('  measured <=175 (149/5000) to 161 with 16 systems',(149/5000/P(161).mean())**(1/14),'using own 14/480',(14/480/P(161).mean())**(1/14))
print('B. cross-policy per piece: #95 player (184.85/184.82) vs #114 theta 0 (183.45)')
for t in(159,160,161):
    a,b=P(t),th(0,t);r=bm(b)/bm(a);d=184.82-183.45
    print(t,'ratio',round(b.mean()/a.mean(),2),ci(r),'per piece',round((b.mean()/a.mean())**(1/d),2),ci(r**(1/d)))
print('C. theta 4 vs theta 0, against 2.1^-2.22 =',2.1**-2.22,' 1.5^-2.22 =',1.5**-2.22)
for t in(157,158,159,160,161):
    a,b=th(0,t),th(4,t);r=bm(b)/bm(a);print(t,round(b.mean()/a.mean(),2),ci(r),'frac<=.193',(r<=.193).mean(),'frac<=.407',(r<=.407).mean(),'per piece',round((a.mean()/b.mean())**(1/2.22),2))
print('   own shape shift of theta 0 by 2 pieces: P0(t-2)/P0(t)')
for t in(159,160,161):
    a=q[0];i=rng.integers(40,size=(20000,40));r=a[i,t-143].mean(1)/a[i,t-141].mean(1)
    print('  ',t,round(a[:,t-143].mean()/a[:,t-141].mean(),3),ci(r))
print('D. stopping in pieces: ln2.349/ln s',{s:round(np.log(2.349)/np.log(s),2) for s in(1.5,1.6,2.1,2.5)}, ' 1.09 pieces =',{s:round(s**1.09,2) for s in(1.5,1.6,2.1,2.5)})
print('E. thresholds shifted, 161 main, against Bound and against the frozen rule (paired)')
R=json.load(open(D+'results/rules.json'))['score/161/main']
sec=lambda n:max(10,3+n/4)
def z(tr,c):
    for i,x in enumerate(tr):
        if x[1]<c[str(7*(i+1))]-1e-9:return 7*(i+1)
    return 10**6
b=np.array([sec(min(g['proof161'] or 10**6,g['locks'],161)) for g in T]);m=P(161)
def ev(d):
    c={a:v+d for a,v in R.items()}
    return np.array([sum(x['mass'] for x in r if x['locks']<=161 and z(x['trail'],c)==10**6) for r in Y]),np.array([sec(min(g['proof161'] or 10**6,g['locks'],161,z(g['trail'],c))) for g in T])
k0,t0=ev(0);i=rng.integers(16,size=(20000,16));j=rng.integers(len(T),size=(20000,len(T)))
for d in(-2,-1,-.5,-.25,0,.25,.5,1,2):
    k,t=ev(d);tb=b[j].mean(1);tn=t[j].mean(1);r=k[i].sum(1)/m[i].sum(1)*tb/tn;rel=(k[i].sum(1)/tn)/(k0[i].sum(1)/t0[j].mean(1))
    print(d,'x Bound',round(k.sum()/m.sum()*b.mean()/t.mean(),2),ci(r),'x frozen',round(k.sum()/k0.sum()*t0.mean()/t.mean(),2),ci(rel))
print('F. hours',t0.mean()/k0.mean()/3600,ci(t0.mean()/bm(k0)/3600),'if P(<=161) really 2x:',t0.mean()/k0.mean()/7200)
