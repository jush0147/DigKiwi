import glob,gzip,numpy as np
R='/home/user/rv-adaptive-worlds/research/adaptive_worlds/games/'
seeds=open('seeds.txt').read().split()
def rd(fs): return {l.split(',')[0]:np.array([float(v) for v in l.strip().split(',')[1:]]) for f in fs for l in open(f)}
new=rd([R+'luck.csv']); mv=[l.split('|')[0].split(',') for l in gzip.open(R+'moves.gz','rt')]
P={k:rd(glob.glob(f'pub/{k}-*.csv')) for k in ('dense','narrow','plain')}
nl=[l.split(',')[0] for l in open(R+'luck.csv')]
print('order==seeds prefix',nl==seeds[:len(nl)],len(nl),'moves',len(mv),[m[0] for m in mv][:len(nl)]==nl, 'locks agree',all(float(m[1])==new[m[0]][0] for m in mv if m[0] in new))
print('mean futures',np.mean([float(m[2]) for m in mv]))
S=seeds[:len(nl)]
r2=(-2*np.log(.05)+np.log(-2*np.log(.05))+1)/300
rad=lambda n: np.sqrt(2*(n*r2+1)/(n*n*r2)*np.log(np.sqrt(n*r2+1)/.05))
def z(v): return np.array([v[3::2].sum(),v[4::2].sum()])
def look(n,A,Bn,luck=True,seeds=S):
    ya=np.array([A[s][0] for s in seeds[:n]]);yb=np.array([Bn[s][0] for s in seeds[:n]])
    za=np.array([z(A[s]) for s in seeds[:n]]);zb=np.array([z(Bn[s]) for s in seeds[:n]])
    d=ya-yb
    if luck:
        h=np.arange(n)%2; e=np.zeros(n)
        for k in (0,1):
            t=h!=k; X=np.vstack([za[t]-za[t].mean(0),zb[t]-zb[t].mean(0)]);Y=np.r_[ya[t]-ya[t].mean(),yb[t]-yb[t].mean()]
            w=np.linalg.lstsq(X,Y,rcond=None)[0]; e[~t]=d[~t]-(za-zb)[~t]@w
        d=e
    m,s=d.mean(),d.std(ddof=1); return m,s,m-s*rad(n),m+s*rad(n),m-1.96*s/n**.5,m+1.96*s/n**.5
for n in (113,130,473):
  for l in (True,False): print(n,l,np.round(look(n,new,P['dense'],l),3))
ub=[look(n,new,P['dense'])[3] for n in range(50,474)]
print('first <.63',next(i+50 for i,u in enumerate(ub) if u<.63),'first <.32',next(i+50 for i,u in enumerate(ub) if u<.32),'first <.24',next((i+50 for i,u in enumerate(ub) if u<.24),None),'n where ub>=.32 after first', sum(u>=.32 for u in ub[next(i for i,u in enumerate(ub) if u<.32):]))
# games after 113 only (fresh)
f=S[113:]; print('fresh 360',np.round(look(360,new,P['dense'],True,f),3)); 
print('vs narrow 473',np.round(look(473,new,P['narrow']),3),'dense-narrow',np.round(look(473,P['dense'],P['narrow']),3))
print('narrow-dense 3000',np.round(look(3000,P['narrow'],P['dense'],True,seeds),3))
d=np.array([new[s][0]-P['dense'][s][0] for s in S]);print('same count',(d==0).sum(),'win',(d<0).sum(),'loss',(d>0).sum(),'mean',np.mean([new[s][0] for s in S]),np.mean([P['dense'][s][0] for s in S]), 'mean dense all',np.mean([P['dense'][s][0] for s in seeds]))
zz=np.array([z(new[s])-z(P['dense'][s]) for s in S]);print('luck diff mean',zz.mean(0),'se',zz.std(0)/473**.5)
sec=np.array([float(m[3])/float(m[1]) for m in mv]); print('sec per lock 1 thread',sec.mean())
T='/home/user/rv-adaptive-worlds/research/adaptive_worlds/timing/'
e,u=[np.loadtxt(T+x+'.csv',delimiter=',') for x in('early','usual')]
for q in (e,u): print('ms',1e3*q[:,3].sum()/q[:,1].sum(),'locks',q[:,1].sum(),'>250',q[:,5].sum(),'max',q[:,4].max())
ix=np.random.default_rng(1).integers(20,size=(20000,20)); r=1-(e[ix,3].sum(1)/e[ix,1].sum(1))/(u[ix,3].sum(1)/u[ix,1].sum(1)); print('saving',1-(e[:,3].sum()/e[:,1].sum())/(u[:,3].sum()/u[:,1].sum()),np.percentile(r,[2.5,97.5]))
