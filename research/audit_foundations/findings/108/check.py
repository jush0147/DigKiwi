# independent recomputation for #108; seed = cluster, bootstrap of a ratio of sums
import glob,os
import numpy as np
D=os.path.dirname(os.path.abspath(__file__))+'/research/autopsy/'
N=['V2','roll','dice','even','x4','x16','x64','beams','x16b','x16deep','x16bm','x16narrow','x16resid']
seeds=open(D+'seeds.txt').read().split(); ix={s:i for i,s in enumerate(seeds)}
S=[];H=[];P=[];G=[];Hf=[];V=[];ends={};best=[];ncand=[]
for f in glob.glob(D+'results/autopsy-*.csv'):
    for l in open(f):
        r=l.strip().split(',')
        if r[1]=='end': assert r[0] not in ends; ends[r[0]]=list(map(int,r[2:])); continue
        p=list(map(int,r[7].split())); g=np.array([list(map(float,x.split(':'))) for x in r[8].split()])
        S.append(ix[r[0]]);H.append(float(r[2]));P.append(p);G.append(g[p,1]);Hf.append(g[p,0]);V.append(g[p,2])
S=np.array(S);H=np.array(H);P=np.array(P);G=np.array(G);Hf=np.array(Hf);V=np.array(V)
T=np.array(list(ends.values())).sum(0); assert set(ends)==set(seeds)
print('seeds',len(set(seeds)),'boards',T[0],'mistakes',len(S),len(S)/T[0],'rows/lock',T[2]/T[1],'resets',T[3],'per seed min/max',np.bincount(S,minlength=128).min(),np.bincount(S).max())
rng=np.random.default_rng(108); W=rng.multinomial(128,[1/128]*128,size=20000)
def cl(x): return np.bincount(S,x,minlength=128)
def rat(a,b):
    a,b=cl(a.astype(float)),cl(b.astype(float)); q=np.percentile(W@a/(W@b),[2.5,97.5]); return f'{a.sum()/b.sum():+.4f} [{q[0]:+.4f}, {q[1]:+.4f}]'
one=np.ones(len(S)); I={k:i for i,k in enumerate(N)}
for k in N[1:]:
    i=I[k]; print(f'{k:10s} chg {np.mean(P[:,i]!=0):.3f} same {np.mean(P[:,i]==P[:,1]):.3f} gain',rat(G[:,i],one),'share',rat(G[:,i],G[:,1]),'share@10',rat(Hf[:,i],Hf[:,1]))
print('--- minus x16');
for k in N[8:]: print(k,rat(G[:,I[k]]-G[:,5],one),'| minus dice',rat(G[:,I[k]]-G[:,2],one))
print('x16-dice',rat(G[:,5]-G[:,2],one),'x64-dice',rat(G[:,6]-G[:,2],one),'x64-x16',rat(G[:,6]-G[:,5],one),'x4-dice',rat(G[:,4]-G[:,2],one),'x4-x64',rat(G[:,4]-G[:,6],one))
print('narrow - x16b',rat(G[:,11]-G[:,8],one),'narrow - deep',rat(G[:,11]-G[:,9],one),'narrow-resid',rat(G[:,11]-G[:,12],one),'roll-narrow',rat(G[:,1]-G[:,11],one))
print('share of what x16 leaves: narrow',rat(G[:,11]-G[:,5],G[:,1]-G[:,5]),'beams',rat(G[:,8]-G[:,5],G[:,1]-G[:,5]),'deep',rat(G[:,9]-G[:,5],G[:,1]-G[:,5]))
print('--- are they mistakes? gain of rollouts lock on fresh futures')
def dec(m,t):
    g=G[m,1]; se2=V[m,1]/64; sd=max(g.var(ddof=1)-se2.mean(),0)**.5
    print(f'{t}: n={m.sum()} hoped {H[m].mean():.3f} real {g.mean():.3f} ratio {g.mean()/H[m].mean():.2f} | measured<=0 {np.mean(g<=0):.3f}, >=0.3 {np.mean(g>=.3):.3f}, >2se {np.mean(g>2*se2**.5):.3f}, <-2se {np.mean(g< -2*se2**.5):.3f} | noise SE {se2.mean()**.5:.3f} true SD {sd:.3f}')
    from scipy.stats import norm
    if sd: print('    normal model: P(true<=0)=%.3f P(true>=.3)=%.3f'%(norm.cdf(0,g.mean(),sd),norm.sf(.3,g.mean(),sd)))
    # nonneg free-form NPMLE on a grid
    grid=np.linspace(-1.5,2.5,161); L=norm.pdf(g[:,None],grid,np.maximum(se2,1e-4)[:,None]**.5); w=np.ones(161)/161
    for _ in range(3000): q=L*w; q/=q.sum(1)[:,None]; w=q.mean(0)
    print('    NPMLE: P(true<=0.0)=%.3f P(|true|<.05)=%.3f P(true>=.1)=%.3f P(true>=.3)=%.3f'%(w[grid<=1e-9].sum(),w[abs(grid)<.05].sum(),w[grid>=.1-1e-9].sum(),w[grid>=.3-1e-9].sum()))
al=np.ones(len(S),bool); left=P[:,6]!=0
dec(al,'all');dec(left,'x64 leaves');dec(~left,'x64 keeps')
for a,b in [(.3,.35),(.35,.45),(.45,.6),(.6,9)]: dec((H>=a)&(H<b),f'hoped {a}-{b}')
print('--- split: share of gain in left',rat(G[:,1]*left,G[:,1]),'boards',left.mean())
print('dice leaves: on left %.3f, on kept %.3f'%(np.mean(P[left,2]!=0),np.mean(P[~left,2]!=0)))
print('split by dice instead: share left',rat(G[:,1]*(P[:,2]!=0),G[:,1]),' by x16',rat(G[:,1]*(P[:,5]!=0),G[:,1]))
print('gain where any of dice/x16/x64 leaves',rat(G[:,1]*((P[:,[2,5,6]]!=0).any(1)),G[:,1]))
f=len(S)/T[0]/(T[2]/T[1])*185
print('pieces: ',{k:round(G[:,I[k]].mean()*f,2) for k in N[1:]})
