import csv,glob,gzip,os
import numpy as np
os.chdir('/tmp/claude-0/s/894924487635/scratchpad/audit/119')
rng=np.random.default_rng(119)
A='research/atlas/results/'
# ---------- own RNG (rand_pcg Mcg128Xsl64 + rand 0.7 gen_range) ----------
M=(1<<128)-1; MUL=0x2360ED051FC65DA44385DF649FCCF645
def seedbytes(s):
    o=b''
    for _ in range(4):
        s=(s*6364136223846793005+11634580027462260723)&(2**64-1)
        x=((s>>18)^s)>>27&0xffffffff; r=s>>59
        o+=(((x>>r)|(x<<(32-r)))&0xffffffff).to_bytes(4,'little')
    return o
class R:
    def __init__(z,seed): z.s=int.from_bytes(seedbytes(seed),'little')|1
    def u64(z):
        z.s=z.s*MUL&M; x=((z.s>>64)^z.s)&(2**64-1); r=z.s>>122
        return ((x>>r)|(x<<(64-r)))&(2**64-1) if r else x
    def rg(z,n):
        zone=2**32-1-((2**32-n)%n)
        while 1:
            m=(z.u64()&0xffffffff)*n
            if m&0xffffffff<=zone: return m>>32
def holes(seed,xor):
    r=R(seed^xor); p=None; o=[]
    while len(o)<100:
        u=r.rg(18); c=0 if u==0 else 9 if u==17 else (u+1)//2
        if c!=p: o.append(c); p=c
    return ''.join(map(str,o))
# ---------- load ----------
L=list(csv.DictReader(open(A+'holes.csv')))
g={}
for r in L: g.setdefault(int(r['holes_seed']),[r['holes'],[]]); g[int(r['holes_seed'])][1].append(int(r['locks'])); assert g[int(r['holes_seed'])][0]==r['holes']
ids=sorted(g); X=np.array([list(map(int,g[i][0])) for i in ids]); Y=np.array([g[i][1] for i in ids],float)
SH={r['seed']:r['holes'] for r in csv.DictReader(open(A+'seed-holes.csv'))}
try:
    from importlib import util
    X0=int(open('xor.txt').read(),0)
    bad=sum(holes(i,X0)!=g[i][0] for i in ids),sum(holes(int(s),X0)!=h for s,h in SH.items())
    print('hole streams regenerated, mismatches: made-up',bad[0],'/1000  real',bad[1],'/',len(SH))
except FileNotFoundError: print('no xor')
one=lambda X:(abs(np.diff(X,axis=1))==1).sum(1).astype(float); back=lambda X:(X[:,2:]==X[:,:-2]).sum(1).astype(float); crowd=lambda X:one(X)+back(X)
c=crowd(X); m=Y.mean(1); V=Y.var(ddof=1); cov=np.cov(Y.T)[0,1]
def pc(v): return np.percentile(v,[2.5,97.5]).round(3)
BI=[rng.integers(0,1000,1000) for _ in range(3000)]
print('n',Y.shape,'mean %.2f sd %.2f min %d'%(Y.mean(),V**.5,Y.min()),'share %.3f'%(cov/V),pc([np.cov(Y[i].T)[0,1]/Y[i].var(ddof=1) for i in BI]))
def feats(X):
    d=abs(np.diff(X,axis=1)); return np.c_[np.stack([(d==i).sum(1) for i in range(1,10)],1),np.stack([(X==k).sum(1) for k in range(10)],1),back(X)].astype(float)
def fit(F,y,r=1.):
    F=F.reshape(len(F),-1); mu,s=F.mean(0),F.std(0)+1e-9; Z=(F-mu)/s; w=np.linalg.solve(Z.T@Z+r*np.eye(Z.shape[1]),Z.T@(y-y.mean())); return lambda G:(G.reshape(len(G),-1)-mu)/s@w+y.mean()
gain=lambda p,Y:1-((Y-p[:,None])**2).mean()/Y.var()
F=feats(X); p=fit(F[:700],m[:700])(F[700:]); pc1=fit(c[:700],m[:700])(c[700:]); T=Y[700:]
sh=cov/V
print('registered: held-out gain %.3f ratio %.2f'%(gain(p,T),gain(p,T)/sh),' crowd alone same split %.3f ratio %.2f'%(gain(pc1,T),gain(pc1,T)/sh))
b=[]
for _ in range(3000):
    i=rng.integers(0,300,300); j=rng.integers(0,1000,1000); s=np.cov(Y[j].T)[0,1]/Y[j].var(ddof=1); b.append((gain(p[i],T[i])/s,gain(pc1[i],T[i])/s,(gain(pc1[i],T[i])-gain(p[i],T[i]))/sh))
b=np.array(b); print('  ratio CI registered',pc(b[:,0]),' crowd',pc(b[:,1]),' diff',pc(b[:,2]))
def cvp(F,ridge,seed):
    o=np.random.default_rng(seed).permutation(1000); q=np.empty(1000)
    for k in range(10): t=o[k::10]; r=np.setdiff1d(o,t); q[t]=fit(F[r],m[r],ridge)(F[t])
    return q
near=np.stack([(abs(X[:,k:]-X[:,:-k])==i).sum(1) for k in range(1,6) for i in range(0 if k>1 else 1,4)],1).astype(float)
P={'crowd':cvp(c,1,1),'neighbours':cvp(one(X),1,1),'back':cvp(back(X),1,1),'20':cvp(F,30,1),'near(1-5 apart)':cvp(near,30,1),'dist only':cvp(F[:,:9],30,1)}
for k,q in P.items(): print('  CV %-16s %.0f%% of ceiling'%(k,100*gain(q,Y)/sh),pc([gain(q[i],Y[i])/(np.cov(Y[i].T)[0,1]/Y[i].var(ddof=1)) for i in BI]),' minus crowd',pc([(gain(q[i],Y[i])-gain(P['crowd'][i],Y[i]))/sh for i in BI]))
b1=np.polyfit(c,m,1); print('slope %.3f'%b1[0],'crowd sd %.2f mean %.1f'%(c.std(ddof=1),c.mean()))
print('true sd of hole-sequence effect %.2f pieces (2 sd = %.2f); crowd part sd %.2f (2 sd %.2f); residual hole sd not from crowd %.2f'%(cov**.5,2*cov**.5,b1[0]*c.std(),2*b1[0]*c.std(),np.sqrt(np.cov((Y-np.polyval(b1,c)[:,None]).T)[0,1])))
print('  2 sd total CI',pc([2*np.cov(Y[i].T)[0,1]**.5 for i in BI]))
# ---------- equal weights? column effect given crowding ----------
def ols(Z,y,name):
    Z=np.c_[np.ones(len(y)),Z]; w,*_=np.linalg.lstsq(Z,y,rcond=None); r=y-Z@w; Ci=np.linalg.inv(Z.T@Z); H=Ci@(Z.T*r**2)@Z@Ci; se=np.sqrt(np.diag(H))
    print('  %-34s'%name,' '.join('%+.3f±%.3f'%(a,1.96*s) for a,s in zip(w[1:],se[1:])),' R2 %.3f'%(1-r.var()/y.var()))
edge=lambda X:((X==0)|(X==9)).sum(1).astype(float)
R2=lambda X:np.c_[one(X),back(X),edge(X)]
print('OLS: neighbours, back, edge-column count'); ols(R2(X),m,'omniscient 1000 sequences')
# ---------- 128 ----------
FW=list(csv.DictReader(open(A+'fewest.csv'))); X1=np.array([list(map(int,SH[r['seed']])) for r in FW]); c1=crowd(X1)
def line(n,x,y):
    f=lambda i:(np.polyfit(x[i],y[i],1)[0],np.corrcoef(x[i],y[i])[0,1]); s=f(np.arange(len(x))); B=np.array([f(rng.integers(0,len(x),len(x))) for _ in range(3000)]); q=pc(B[:,0]); r=B[:,1]
    print('%-18s n %d slope %+.3f'%(n,len(x),s[0]),q,'R2 %.1f%%'%(100*s[1]**2),'corr CI',pc(r))
for k in list(FW[0])[1:]: line(k,c1,np.array([float(r[k]) for r in FW]))
y1=np.array([float(r['beam_240000']) for r in FW]); print('mean diff widths %.2f'%(Y.mean()-y1.mean()))
q=y1.mean()+b1[0]*(c1-c.mean()); q2=y1.mean()+b1[0]*(c1-c1.mean()); print('128: R2 with slope frozen at %.3f: %.1f%%'%(b1[0],100*(1-((y1-q2)**2).mean()/y1.var())))
q=fit(F,m,1)(feats(X1)); q3=fit(near,m,30)(np.stack([(abs(X1[:,k:]-X1[:,:-k])==i).sum(1) for k in range(1,6) for i in range(0 if k>1 else 1,4)],1).astype(float))
for n,z in (('crowd',c1),('20 features, frozen',q),('near, frozen',q3)): print('  128 corr %-22s %.3f'%(n,np.corrcoef(z,y1)[0,1]))
# ---------- 3000 ----------
arm={}
for f in glob.glob('research/dense_leaf/results/*.csv'):
    a=os.path.basename(f).split('-')[0]
    for l in open(f): v=l.split(','); assert v[0] not in arm.setdefault(a,{}); arm[a][v[0]]=int(v[1])
S=sorted(arm['dense']); assert all(set(v)==set(S) for v in arm.values()); X3=np.array([list(map(int,SH[s])) for s in S]); c3=crowd(X3)
print('overlap 3000 with 128:',len(set(S)&{r['seed'] for r in FW}),' max pieces',max(max(v.values()) for v in arm.values()))
Y3=np.array([[arm[a][s] for a in ('dense','narrow','plain')] for s in S],float)
for j,a in enumerate(('dense','narrow','plain')): line('legal '+a,c3,Y3[:,j])
line('legal mean',c3,Y3.mean(1)); print('corr between arms',np.corrcoef(Y3.T).round(2).tolist())
ols(R2(X3),Y3.mean(1),'legal 3000, mean of 3')
# ---------- #97's public seeds ----------
for f in ('g3','g4'):
    r=[l.strip().split(',') for l in gzip.open('research/luck/data/streams_%s.csv.gz'%f,'rt')]; print(f,len(r),'overlap with 3000:',len({a[0] for a in r}&set(S)),' with 128:',len({a[0] for a in r}&{q['seed'] for q in FW}))
# lowest-crowd tail
print('games <=157 on lowest / highest 10%% by crowd: %d / %d'%tuple((Y[np.argsort(c,kind='stable')[s]]<=157).sum() for s in (slice(0,100),slice(900,1000))))
# ---------- robustness ----------
print('--- robustness')
D=lambda X:np.stack([(abs(np.diff(X,axis=1))==i).sum(1) for i in range(1,9)],1).astype(float)
def wald(Xx,y,w,Z):
    Z=np.c_[np.ones(len(y)),Z]; b_=np.linalg.lstsq(Z,y,rcond=None)[0]; r=y-Z@b_; Ci=np.linalg.inv(Z.T@Z); H=Ci@(Z.T*r**2)@Z@Ci; w=np.r_[0,w]; return w@b_,1.96*np.sqrt(w@H@w)
for n,x,y in (('omniscient',X,m),('128 beam 240000',X1,y1),('legal mean of 3',X3,Y3.mean(1))):
    Z=np.c_[edge(x),D(x),back(x)]; e=np.zeros(Z.shape[1]); e[0]=1
    print('%-16s edge given all distance counts and back: %+.3f±%.3f'%((n,)+wald(x,y,e,Z)),' edge sd %.2f'%edge(x).std(),' edge alone: %+.3f±%.3f'%wald(x,y,np.array([1.]),edge(x)[:,None]),' neighbours minus back: %+.3f±%.3f'%wald(x,y,np.array([1.,-1.,0.]),R2(x)))
f3=np.stack([(abs(X3[:,k:]-X3[:,:-k])==i).sum(1) for k in range(1,6) for i in range(0 if k>1 else 1,4)],1).astype(float)
yy=Y3.mean(1)
for n,z in (('crowd',c3),('20 frozen',fit(F,m,1)(feats(X3))),('near frozen',fit(near,m,30)(f3))): print('legal corr',n,'%.3f'%np.corrcoef(z,yy)[0,1])
cc=[(-Y[i].mean(),) for i in range(1)]
e=[np.cov(Y3[:,a],Y3[:,b_])[0,1] for a,b_ in ((0,1),(0,2),(1,2))]; print('legal same-seed covariances',np.round(e,2),'crowd variance',round((np.polyfit(c3,yy,1)[0]*c3.std())**2,2))
nz=fit(near,m,30)(f3); B=[]
for _ in range(3000):
    i=rng.integers(0,3000,3000); B.append(np.corrcoef(nz[i],yy[i])[0,1]**2-np.corrcoef(c3[i],yy[i])[0,1]**2)
print('legal mean of 3: R2 near minus crowd %.3f'%(np.corrcoef(nz,yy)[0,1]**2-np.corrcoef(c3,yy)[0,1]**2),pc(B))
