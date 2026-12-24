import json,glob,numpy as np
D='/tmp/claude-0/s/894924487635/scratchpad/audit/120/';S=open(D+'seeds.txt').read().split()
def g(n):
    d={}
    for f in glob.glob(D+'research/batch/results/glimpse-%s-?/games.csv'%n):
        for l in open(f):v=l.split(',');d[v[0]]=float(v[1])
    return np.array([d[s] for s in S])
Ks=[6,8,10,14,20,30,45,70];A=np.stack([g('k%d'%k) for k in Ks]);d9=g('k6d9');w20,w70=g('k20w'),g('k70w')
rng=np.random.default_rng(7);I=rng.integers(0,128,(20000,128))
def cross(m,end,start=None):
    m=m.copy();m[0]=m[0] if start is None else start
    t=(m[0]+end)/2;i=next(j for j in range(8) if m[j]<=t);return Ks[i-1]+(Ks[i]-Ks[i-1])*(m[i-1]-t)/(m[i-1]-m[i])
B=A[:,I].mean(2).T
W=A.copy();W[4]=w20;BW=W[:,I].mean(2).T;b70=w70[I].mean(1);b9=d9[I].mean(1)
def show(n,pt,b):b=np.array(b);print(n,'extra %.2f'%(pt-6),np.round(np.percentile(b,[2.5,97.5])-6,2),'P(K<=10)=%.3f'%(b<=10).mean())
m,mw=A.mean(1),W.mean(1)
show('w256 legal',cross(m,m[-1]),[cross(x,x[-1]) for x in B])
show('w256 from9',cross(m,m[-1],d9.mean()),[cross(x,x[-1],s) for x,s in zip(B,b9)])
show('w1024 legal',cross(mw,w70.mean()),[cross(x,e) for x,e in zip(BW,b70)])
show('w1024 from9',cross(mw,w70.mean(),d9.mean()),[cross(x,e,s) for x,e,s in zip(BW,b70,b9)])
show('161.05 legal',cross(mw,161.05),[cross(x,161.05) for x in BW])
show('161.05 from9',cross(mw,161.05,d9.mean()),[cross(x,161.05,s) for x,s in zip(BW,b9)])
for t in (0,1,2,2.76):
    x=mw.copy();x[:4]-=t;print('short arms also gain',t,'extra %.2f / 161.05 %.2f'%(cross(x,w70.mean())-6,cross(x,161.05)-6))
print('share of way at Next-7, Next-9, by endpoint',[(round((m[0]-m[1])/(m[0]-e),2),round((m[0]-m[2])/(m[0]-e),2)) for e in (m[-1],w70.mean(),161.05)])
def ci(x):return '%.2f [%.2f, %.2f]'%(x.mean(),*np.percentile(x[I].mean(1),[2.5,97.5]))
Z={}
for f in('results','suffix_ablation'):
    for l in open(D+f+'.jsonl'):q=json.loads(l);Z.setdefault(q['arm'],{})[str(q['seed'])]=float(q['pieces'])
Z={a:np.array([v[s] for s in S]) for a,v in Z.items()};print({a:len(v) for a,v in Z.items()})
step=d9-A[1];print('step',ci(step))
for n,x in(('hole9-hole_inf',Z['hole9']-Z['hole_inf']),('piece-both',Z['piece']-Z['both'])):print(n,ci(x),'pieces left per piece',ci((step-x)/2))
print('per piece later: 8-10',ci((A[1]-A[2])/2),'10-14',ci((A[2]-A[3])/4),'first-second',ci((step-(A[1]-A[2]))/2))
gap=(A[0]-A[2])-(Z['legal']-Z['both']);s=Z['both']-Z['both_s6'];r=s[I].mean(1)/gap[I].mean(1)
print('gap',ci(gap),'suffix',ci(s),'ratio %.2f'%(s.mean()/gap.mean()),np.percentile(r,[2.5,97.5]),'left',ci(gap-s),'direct left',ci(Z['both_s6']-A[2]),'prior',ci(Z['both_p0']-Z['both']))
