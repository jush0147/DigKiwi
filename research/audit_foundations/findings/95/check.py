"""Independent recomputation for #95 (does not import the authors' code)."""
import json,glob,os,math
import numpy as np
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'research/restart_value/')
rd=lambda f:[json.loads(l) for l in open(f)]
seeds=[l.split()[1] for l in open(R+'systems.txt')]
S=[rd(R+f'results/systems/{s}.jsonl') for s in seeds]
T=sum([rd(f) for f in sorted(glob.glob(R+'results/games/test-*'))],[])
F=sum([rd(f) for f in sorted(glob.glob(R+'results/games/fit-*'))],[])
rules=json.load(open(R+'results/rules.json'))
sec=lambda n,p=4.,fl=10.,s0=3.:max(fl,s0+n/p)
def quit(tr,cut,col):
    for i,x in enumerate(tr):
        if x[col]<cut[str(7*(i+1))]-1e-9:return 7*(i+1)
    return 10**6
def pf(g,t):return g[f'proof{t}'] or 10**6
print('test',len(T),'fit',len(F),'dup',len(T)-len({(g['seed'],g['game']) for g in T}),'mean',np.mean([g['locks'] for g in T]))
def ev(t,case,col,p=4.,fl=10.,s0=3.,cut=None):
    cut=cut or rules[f"{['rows','score'][col]}/{t}/{case}"]
    b=np.array([sec(min(pf(g,t),g['locks'],t),p,fl,s0) for g in T])
    q=np.array([sec(min(pf(g,t),g['locks'],t,quit(g['trail'],cut,col)),p,fl,s0) for g in T])
    m=np.array([sum(x['mass'] for x in r if x['locks']<=t) for r in S])
    k=np.array([sum(x['mass'] for x in r if x['locks']<=t and quit(x['trail'],cut,col)==10**6) for r in S])
    return b,q,m,k
rng=np.random.default_rng(95)
for t in(159,161):
  for case,(p,fl) in dict(main=(4.,10.),cap12=(4.,5.),slow=(3.5,10.)).items():
    for col in(1,0):
        b,q,m,k=ev(t,case,col,p,fl)
        i=rng.integers(16,size=(20000,16));tr=b.mean()/q.mean()
        bs=k[i].sum(1)/m[i].sum(1)*tr
        print(t,case,'score' if col else 'rows',f'P={m.mean():.3g} bound={b.mean():.2f} new={q.mean():.2f} keep={k.sum()/m.sum():.3f} ratio={k.sum()/m.sum()*tr:.3f}',np.percentile(bs,[2.5,97.5]).round(2))
for col in(1,0):
    b,q,m,k=ev(161,'main',col);tr=b.mean()/q.mean();cut=rules[f"{['rows','score'][col]}/161/main"]
    print('\n==161 main',['rows','score'][col],'time ratio',tr,'need keep for 1.3:',1.3/tr,'hours/hit',q.mean()/k.mean()/3600)
    for s,a,c,r in zip(seeds,m,k,S):
        w=[x for x in r if x['locks']<=161]
        d={}
        for x in w:
            e=d.setdefault(x['root'],[0,0,0,set()]);e[0]+=x['mass'];z=quit(x['trail'],cut,col);e[1]+=x['mass']*(z==10**6);e[2]+=1;e[3].add(z)
        print(f'{s:>20} share={a/m.sum():.3f} keep={c/a if a else float("nan"):.2f} n={len(w)}',{x:(round(e[0]/m.sum(),3),round(e[1]/e[0],2),e[2],sorted(e[3])[:4]) for x,e in d.items()})
    print('halves keep',k[:8].sum()/m[:8].sum(),k[8:].sum()/m[8:].sum(),'P',m[:8].mean(),m[8:].mean())
    loo=[(k.sum()-k[i])/(m.sum()-m[i])*tr for i in range(16)];print('LOO ratio',min(loo),max(loo))
    r=k.sum()/m.sum();se=np.std(k-r*m,ddof=1)/4/m.mean()
    print('linearised t15 CI ratio',(r-2.131*se)*tr,(r+2.131*se)*tr,'equal-weight system keep',np.nanmean(k/m))
    rt=[]
    for r_ in S:
        d={}
        for x in r_:
            if x['locks']<=161:
                e=d.setdefault(x['root'],[0,0]);e[0]+=x['mass'];e[1]+=x['mass']*(quit(x['trail'],cut,col)==10**6)
        rt+=d.values()
    rt=np.array(rt);print('ancestors',len(rt),'eff',rt[:,0].sum()**2/(rt[:,0]**2).sum(),'system eff',m.sum()**2/(m**2).sum())
# score minus rows
b,q1,m,k1=ev(161,'main',1);_,q0,_,k0=ev(161,'main',0)
i=rng.integers(16,size=(20000,16));x=(k1[i].sum(1)/q1.mean())/(k0[i].sum(1)/q0.mean());print('\nscore/rows',k1.sum()/k0.sum()*q0.mean()/q1.mean(),np.percentile(x,[2.5,97.5]),(x<=1).mean())
for s0 in(3,5,8):
  for p in(4.,2.,1.):
    print('setup',s0,'pps',p,'frozen main cut ratio',[round(float(k.sum()/m.sum()*b.mean()/q.mean()),2) for c in(1,0) for b,q,m,k in[ev(161,'main',c,p,10.,s0)]])
# simplest baseline: single lock-28 cut
ps={t:np.mean([sum(x['mass'] for x in r if x['locks']<=t) for r in S]) for t in range(157,167)}
print('slope',{t:round(ps[t]/ps[t-1],2) for t in ps if t-1 in ps},'161->166 per piece',(ps[166]/ps[161])**.2)
g=[x['locks'] for x in T+F];print('real games <=166,170,175',[sum(y<=c for y in g) for c in(166,170,175)],len(g))
# calibration of retention with real good games: 161 rule on real games <=175 vs others, lock-28 score
for c in(170,173,175,178):
    h=[x for x in T+F if x['locks']<=c]
    print('real <=',c,len(h),'kept by 166 score rule',sum(quit(x['trail'],rules['score/166/main'],1)==10**6 for x in h),'rows',sum(quit(x['trail'],rules['rows/166/main'],0)==10**6 for x in h),'pass lock28 score cut161',sum(x['trail'][3][1]>=rules['score/161/main']['28'] for x in h))
print('\n--- extra ---')
b,q,m,k=ev(161,'main',1);i=rng.integers(16,size=(20000,16))
print('hours/hit CI',np.percentile(q.mean()/k[i].mean(1)/3600,[2.5,97.5]),'P CI',np.percentile(m[i].mean(1),[2.5,97.5]))
base=rules['score/161/main']
for d in(-2,-1,-.5,0,.5,1,2):
    c={a:v+d for a,v in base.items()};b,q,m,k=ev(161,'main',1,cut=c);print('shift',d,'keep',round(k.sum()/m.sum(),3),'time',round(q.mean(),2),'ratio',round(k.sum()/m.sum()*b.mean()/q.mean(),2))
c={a:(v if a=='28' else -99) for a,v in base.items()};b,q,m,k=ev(161,'main',1,cut=c);print('lock-28 check only: keep',k.sum()/m.sum(),'time',q.mean(),'ratio',k.sum()/m.sum()*b.mean()/q.mean())
b,q,m,k=ev(161,'main',1);print('stopped at/before 28 in test',np.mean([quit(g['trail'],base,1)<=28 for g in T]))
# random-walk check of retention, independent of the split runs (parameters from fit games)
def rw(col,cut,t=161,N=400000):
    G=[g for g in F if len(g['trail'])==22];X=np.array([[x[col] for x in g['trail']] for g in G],float)
    d=(X[:,-1]-X[:,0]).mean()/21;s0=X[:,0].std(ddof=1);sp=math.sqrt((X[:,-1].var(ddof=1)-s0**2)/21)
    y=np.array([g['locks']-154 for g in G]);sl,ba=np.polyfit(X[:,-1],y,1);err=math.sqrt(((y-ba-sl*X[:,-1])**2).sum()/(len(y)-2))
    # tilt increments so typical paths hit, then weight
    need=(7.5-ba)/sl;tot=need-X[:,0].mean()-21*d;V=s0**2+21*sp**2+(err/sl)**2
    sh=tot/V;a=rng.normal(X[:,0].mean()+sh*s0**2,s0,N);z=[a];lw=-sh*(a-X[:,0].mean())+sh*sh*s0**2/2
    for j in range(21):
        e=rng.normal(d+sh*sp**2,sp,N);lw+=-sh*(e-d)+sh*sh*sp**2/2;z.append(z[-1]+e)
    z=np.array(z).T;u=np.array([.5*math.erfc(-(161.5-154-ba-sl*v)/err/math.sqrt(2)) for v in z[:,-1]])
    w=np.exp(lw)*u;c=np.array([cut[str(7*(j+1))] for j in range(22)])
    return w.mean(),(w*(z>=c).all(1)).sum()/w.sum()
for col,n in((1,'score'),(0,'rows')):print('random walk P, keep',n,rw(col,rules[f'{n}/161/main']))
