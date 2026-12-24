import glob, numpy as np
from scipy import stats
H='/tmp/claude-0/s/894924487635/scratchpad/audit/116/research/'
g=np.random.default_rng(2026)
L=lambda p:np.array([[float(v) for v in open(f).read().split(',')] for f in sorted(glob.glob(H+p))])
C,N=L('rare/plain/C/*.txt'),L('batch/results/tilt-*/?????-0.txt')
P=lambda t:C[:,25-(163-t)]; Q=lambda t:N[:,25-(161-t)]
def bs(x,k): return x[g.integers(len(x),size=(k,len(x)))]
def ms(X): return X.mean(-1),X.std(-1,ddof=1)/X.shape[-1]**.5
def boot_t(x,y,K=20000):   # studentised on log R
    mx,sx=ms(x);my,sy=ms(y);l=np.log(my/mx);se=np.hypot(sx/mx,sy/my)
    a,b=ms(bs(x,K));c,d=ms(bs(y,K));ok=(a>0)&(c>0)&(b>0)&(d>0)
    t=(np.log(c[ok]/a[ok])-l)/np.hypot(b[ok]/a[ok],d[ok]/c[ok])
    lo,hi=np.percentile(t,[2.5,97.5]);return np.exp([l-hi*se,l-lo*se])
def bca(x,y,K=20000):
    th=np.log(y.mean()/x.mean());d=np.log(bs(y,K).mean(1)/np.maximum(bs(x,K).mean(1),1e-300))
    z0=stats.norm.ppf((d<th).mean())
    jx=np.array([np.log(y.mean()/np.delete(x,i).mean()) for i in range(len(x))]);jy=np.array([np.log(np.delete(y,i).mean()/x.mean()) for i in range(len(y))])
    ux=(len(x)-1)*(jx.mean()-jx)/len(x);uy=(len(y)-1)*(jy.mean()-jy)/len(y);u=np.r_[ux,uy]
    a=(u**3).sum()/(6*(u**2).sum()**1.5);z=stats.norm.ppf([.025,.975]);p=stats.norm.cdf(z0+(z0+z)/(1-a*(z0+z)))
    return np.exp(np.percentile(d,100*p))
def perm(x,y,K=50000):
    p=np.r_[x,y];n=len(x);I=g.permuted(np.tile(np.arange(len(p)),(K,1)),axis=1);X,Y=p[I[:,:n]],p[I[:,n:]]
    f=lambda X,Y:(lambda a,b,c,d:(np.log(np.maximum(c,1e-300)/np.maximum(a,1e-300)),np.log(np.maximum(c,1e-300)/np.maximum(a,1e-300))/np.hypot(b/np.maximum(a,1e-300),d/np.maximum(c,1e-300))))(*ms(X),*ms(Y))
    s,t=f(X,Y);s0,t0=f(x[None],y[None]);return [(s>=s0).mean(),(abs(s)>=abs(s0)).mean(),(t>=t0).mean(),(abs(t)>=abs(t0)).mean()]
for t in(161,160,159):
    x,y=P(t),Q(t);d=bs(y,40000).mean(1)/bs(x,40000).mean(1)
    print(t,'R %.2f zeros %d/%d'%(y.mean()/x.mean(),(x==0).sum(),(y==0).sum()),'percentile',np.percentile(d,[2.5,97.5]).round(2),'share<=1 %.4f'%(d<=1).mean(),'BCa',bca(x,y).round(2),'boot-t',boot_t(x,y).round(2),'perm mean(1s,2s) stud(1s,2s)',np.round(perm(x,y),4),'MWU %.4f'%stats.mannwhitneyu(y,x).pvalue)
    mx,sx=ms(x);my,sy=ms(y);l=np.log(my/mx);se=np.hypot(sx/mx,sy/my);print('   log-delta',np.exp(l+np.array([-1.96,1.96])*se).round(2))
# type I error of the registered rule, true ratio 1
def rule(dx,dy,reps=2500,K=800):
    u=[]
    for _ in range(reps):
        x,y=dx(16),dy(40)
        if x.sum()==0 or y.sum()==0: u.append(0. if x.sum()==0 and y.sum()>0 else 1.);continue
        u.append(np.mean(g.multinomial(40,[1/40]*40,size=K)@y/40<=g.multinomial(16,[1/16]*16,size=K)@x/16))
    return np.array(u)
x,y=P(161),Q(161);nx,ny=x/x.mean(),y/y.mean();obs=np.sort(bs(y,100000).mean(1)/bs(x,100000).mean(1))
E=lambda v:lambda n:g.choice(v/v.mean(),n)
def LN(v):
    z=(v==0).mean();s=np.log(v[v>0]).std(ddof=1);return lambda n:(g.random(n)>=z)/(1-z)*np.exp(s*g.standard_normal(n)-s*s/2)
def GA(v):
    z=(v==0).mean();w=v[v>0];k=stats.gamma.fit(w/w.mean(),floc=0)[0];return lambda n:(g.random(n)>=z)/(1-z)*g.gamma(k,1/k,n)
def smooth(v,h=.3): # smoothed resample
    w=v/v.mean();return lambda n:g.choice(w,n)*np.exp(h*g.standard_normal(n)-h*h/2)
y0=np.delete(y,y.argmax())
def mixt(p,big): # ordinary groups like narrow without 71017, plus a big weight with frequency p
    b=y0/y0.mean();m=1-p+p*big;return lambda n:np.where(g.random(n)<p,big,g.choice(b,n))/m
big=y.max()/y0.mean();print('largest / mean of rest %.1f'%big,'log sd plain %.2f narrow %.2f narrow w/o top %.2f'%tuple(np.log(v[v>0]).std(ddof=1) for v in(x,y,y0)))
S={'own/own':(E(x),E(y)),'plain shape both':(E(x),E(x)),'narrow both':(E(y),E(y)),'narrow w/o 71017 both':(E(y0),E(y0)),
'pooled, each scaled to mean 1':(E(np.r_[nx,ny]),)*2,'pooled raw (R=1 null)':(E(np.r_[x,y]),)*2,'smoothed narrow both':(smooth(y),)*2,'smoothed own':(smooth(x),smooth(y)),
'lognormal own fits':(LN(x),LN(y)),'lognormal narrow fit both':(LN(y),)*2,'gamma own fits':(GA(x),GA(y)),'gamma narrow both':(GA(y),)*2,
'big weight 1/80 both':(mixt(1/80,big),)*2,'big 1/40 both':(mixt(1/40,big),)*2,'big 1/20 both':(mixt(1/20,big),)*2,'big 1/56 both (1 seen in 56)':(mixt(1/56,big),)*2}
for n,(a,b) in S.items():
    u=rule(a,b);q=np.percentile(u,2.5);print('%-32s P(lower>1) %.1f%%  P(upper<1) %.1f%%  calibrated lower %.2f  p-value of observed %.3f'%(n,100*(u<.025).mean(),100*(u>.975).mean(),np.quantile(obs,q),(u<=(obs<=1).mean()).mean()))
