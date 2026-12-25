import csv,glob,math,numpy as np
D='../w126/research/variance/results/'
boards=[];tried=0;sel=[];ident=[]
for f in sorted(glob.glob(D+'*.csv')):
    cur=None
    for r in csv.reader(open(f)):
        if r[0]=='S': cur=(r[1],r[2]);sel.append(float(r[3]));boards.append([]);ident.append(cur);
        elif r[0]=='B':
            assert (r[1],r[2])==cur and int(r[3])==len(boards[-1]); boards[-1].append([float(v) for v in r[4:]])
        elif r[0]=='E': tried+=int(r[2]);print(r)
X=np.array(boards).reshape(-1,8,2,6);sel=np.array(sel);seed=np.array([int(i[0]) for i in ident])
print(X.shape,tried,'screen',abs(sel).max(),'dup',len(set(ident)))
def st(bl,k):
    n=64*len(bl);A,B,AA,BB,AB,e=X[:,bl,k].sum(1).T
    va=(AA-A*A/n)/(n-1);vb=(BB-B*B/n)/(n-1);c=(AB-A*B/n)/(n-1)
    return (A-B)/n,va-vb,va,vb,c,e/n
rng=np.random.default_rng(7);N=len(X);seeds=np.unique(seed)
def ci(f,n=4000):
    a=[f(rng.integers(N,size=N)) for _ in range(n)]
    g=[np.where(seed==s)[0] for s in seeds]
    b=[f(np.concatenate([g[j] for j in rng.integers(10,size=10)])) for _ in range(n)]
    p=f(np.arange(N));return '%.3f board[%.3f,%.3f] seed[%.3f,%.3f]'%(p,*np.percentile(a,[2.5,97.5]),*np.percentile(b,[2.5,97.5]))
G=184*N/tried;print('G',G)
for k in (0,1):
    m1,v1,a1,b1,c1,e1=st(range(4),k);m2,v2,a2,b2,c2,e2=st(range(4,8),k)
    print('==',(10,20)[k],'var',(a1+b1+a2+b2).mean()/4,'same',e1.mean(),'mean paired corr',np.mean((c1+c2)/2/np.sqrt((a1+a2)*(b1+b2)/4)))
    print('corr',ci(lambda i:np.corrcoef(v1[i],v2[i])[0,1]));print('sd',ci(lambda i:max(np.mean(v1[i]*v2[i]),0)**.5), 'centered',np.cov(v1,v2)[0,1]**.5)
    s=np.sign(v1);print('sel',ci(lambda i:(s*v2)[i].mean()),'| mean',ci(lambda i:(s*m2)[i].mean()))
    s2=np.sign(v2);print('sel reversed',(s2*v1).mean(),(s2*m1).mean())
    # is V2's first choice better? sign of raw mean
    m,v=(m1+m2)/2,(v1+v2)/2;print('first-second mean',m.mean(),'var',v.mean(),'corr mv',np.corrcoef(m,v)[0,1],'|m|<.3',np.mean(abs(m)<.3),'sd m',m.std())
    for t in (2.1,2.7,2.9,3.2):
      T=math.log(t)
      for R in (.54,):
        a,b=T/R,T*T/2/R/R
        g1=(np.sign(a*m1+b*v1)-np.sign(m1))/2*(a*m2+b*v2);g2=(np.sign(a*m2+b*v2)-np.sign(m2))/2*(a*m1+b*v1);g=(g1+g2)/2
        print(t,'odds 1->2',ci(lambda i:math.exp(G*g1[i].mean())),'2->1',round(math.exp(G*g2.mean()),2),'crossfit',ci(lambda i:math.exp(G*g[i].mean())))
        # vs baseline: first choice of V2
        mm,vv,mv=np.mean(m1*m2),np.mean(v1*v2),np.mean(m1*v2+m2*v1)/2
        S=math.sqrt(a*a*mm+b*b*vv+2*a*b*mv);am=(a*mm+b*mv)/mm**.5
        print('   perfect gauss',math.exp(G*math.sqrt(2/math.pi)*(S-am)/2),'gain factor 1/2 check')
