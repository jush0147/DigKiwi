"""early_line.py RESULTS LEAVE_DIR   Where the walk goes wrong before lock 30 (its start, or its spread), and what other early lines would do to real hits of at most 170, 172, 175 on stored games. After the fact."""
import sys,glob,gzip,numpy as np
R,L=sys.argv[1:]; sys.path.insert(0,L); import rule
rule.H=.1; rule.x=np.arange(700)*.1+145; rule.S0,rule.S1=.655**.5,.2073**.5; A,B,C=-8.126,1.8588,1.286; x=rule.x
G={}
for f in glob.glob(R+'/leave-trace-*/trace.csv.gz'):
    for l in gzip.open(f,'rt'): s,n,i,r,c=l.strip().split(','); G.setdefault(s,(int(n),[]))[1].append((int(i),int(r),float(c)))
lst={k:[l.strip().split(',') for l in open(f'{L}/{k}.txt')] for k in('good','some')}
good=[(s,G[s][0]) for s,n in lst['good'] if s in G and G[s][0]==int(n)]; some=[(s,G[s][0]) for s,_ in lst['some'] if s in G]
def est(s):
    e=np.full(230,np.nan)
    for i,r,c in G[s][1]:
        if i<230: e[i]=i+A+B*r+C*c
    return e
Es=np.array([est(s) for s,_ in some]); Ns=np.array([n for _,n in some]); Eg=np.array([est(s) for s,_ in good]); Ng=np.array([n for _,n in good])
def walk(cut,mean,sd0,T,upto):
    s=rule.S1*(100/T)**.5; w=np.arange(-int(5*s/.1),int(5*s/.1)+1)*.1; k=np.exp(-w*w/2/s/s); k/=k.sum(); p=np.exp(-(x-mean)**2/2/sd0**2) if sd0 else (abs(x-mean)<.05)*1.; p/=p.sum(); o={}
    for n in range(max(upto)+1):
        p=p*(x<=cut[n]+1e-9); 
        if n in upto: o[n]=p.sum()
        p=np.convolve(p,k,'same')
    return o
T=165; cut=np.array(rule.solve(T,5.)[2]); cut[cut>=214]=np.inf; U=(12,15,20,30,40)
al=lambda E,c:np.logical_and.accumulate(~(E[:,:len(c)]>c),1)
print('share left, floor 5, target 165; stored:',{n:round(float(al(Es,cut)[:,n].mean()),3) for n in U})
for name,m,s in (('walk as used',183.1,0),('start at the stored mean',np.nanmean(Es[:,0]),0),('and the spread at the start',np.nanmean(Es[:,0]),Es[:,0].std()),('spread only',183.1,Es[:,0].std())): print(' ',name,round(m,2),round(s,2),{n:round(float(v),3) for n,v in walk(cut,m,s,T,U).items()})
M={f:np.where((c:=np.array(rule.solve(T,f)[2]))>=214,np.inf,c) for f in (10.,7.5)}; M[5.]=cut; W={10.:185/3687,7.5:4/3687,5.:3498/3687}
print('of 3677 games, with 185, 4 and 3498 starts at 10, 7.5 and 5 s, left after a lock (standard error):',', '.join(f'{n}: {3677*sum(W[f]*al(Es,M[f])[:,n].mean() for f in W):.0f} ({3677*al(Es,cut)[:,n].std()/len(Es)**.5:.0f})' for n in (12,15,20,30,40,60,80,100,120,150)))
rng=np.random.default_rng(1)
print('early lines: added to the line before lock 30 (fading to none by 40); 5 s between starts, 2 s to start')
for T in (170,172,175):
    c0=np.array(rule.solve(T,5.)[2]); c0[c0>=214]=np.inf; h=Ng<=T; base=None; I=rng.integers(0,len(Ns),(4000,len(Ns))); K=rng.integers(0,h.sum(),(4000,h.sum()))
    for d in (-.6,-.3,0,.3,.6,1.,2.,99.):
        n=np.arange(len(c0)); c=c0+d*np.clip((40-n)/10,0,1)
        def leave(E,N):
            a=E[:,:len(c)]>c; f=np.where(a.any(1),a.argmax(1),999); return f
        keep=(leave(Eg[h],Ng[h])>=Ng[h]).astype(float); q=np.minimum(np.minimum(leave(Es,Ns),Ns),T); t=np.maximum(5,2+q/4); 
        if d==-.6: res=[]
        res.append((d,keep,t))
    b=[r for r in res if r[0]==0][0]
    for d,k,t in res:
        v=k.mean()/t.mean()/(b[1].mean()/b[2].mean()); V=k[K].mean(1)/t[I].mean(1)/(b[1][K].mean(1)/b[2][I].mean(1)); print(f'  target {T}, {h.sum()} real hits, {d:+5.1f}: keeps {k.mean():.0%}, {t.mean():.1f} s, x{v:.3f} [{np.percentile(V,2.5):.3f}, {np.percentile(V,97.5):.3f}]')
    lost=Eg[h][:,:len(c0)]>c0; f=np.where(lost.any(1),lost.argmax(1),999); print('   real hits lost at locks under 20 / 20-39 / 40 and later:',(f<20).sum(),((f>=20)&(f<40)).sum(),((f>=40)&(f<999)).sum())
