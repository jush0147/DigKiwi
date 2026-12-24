"""The judge restarts with dice seed 1 for every game. If that shifts the garbage luck, slot means repeat across seed sets."""
import csv,glob,numpy as np,collections,re
R='batch/research/batch/results'; T={}
names=sorted({re.sub(r'-\d+$','',p.split('/')[-2]) for p in glob.glob(R+'/dev-*/games.csv')})
def load(fs): return np.array([[float(x) for x in r] for f in fs for r in csv.reader(open(f))])
for n in names:
    v=load([f for f in glob.glob(f'{R}/{n}-*/games.csv') if re.fullmatch(re.escape(n)+r'-\d+',f.split('/')[-2])])
    if v.shape[1]!=16: print(n,v.shape); continue
    v=v[np.argsort(v[:,0])]; T[n]=v; c=v[:,4:]; t=c.mean(0)/(c.std(0)/len(v)**.5)
    print(f'{n:12s} {len(v)} seeds {v[0,0]:.0f}-{v[-1,0]:.0f} mean {v[:,1].mean():.2f} piece t {np.round(t[::2],1)} garbage t {np.round(t[1::2],1)} garbage mean {c[:,1::2].mean(0).round(3)}')
b=T['dev-base']; 
for n,v in T.items():
    if len(v)==len(b) and (v[:,0]==b[:,0]).all():
        d=v[:,1]-b[:,1]; dz=np.c_[(v-b)[:,4::2].sum(1),(v-b)[:,5::2].sum(1)]
        X=np.c_[np.ones(len(d)),dz]; w=np.linalg.lstsq(X,d,rcond=None)[0]; print(n,'raw',d.mean().round(3),'adj',w[0].round(3))
A={k:load(glob.glob(f'research/dense_leaf/results/{k}-*.csv')) for k in('plain','narrow','dense')}
A={k:v[np.lexsort((v[:,0],))] for k,v in A.items()}
print('formal, garbage luck left out (piece luck has an exact expectation)')
for a,b_ in(('dense','narrow'),('dense','plain'),('narrow','plain')):
    d=A[a][:,1]-A[b_][:,1]; q=(A[a]-A[b_])
    for lab,Z in(('piece only',q[:,4::2].sum(1)[:,None]),('piece+garbage',np.c_[q[:,4::2].sum(1),q[:,5::2].sum(1)])):
        X=np.c_[np.ones(len(d)),Z]; w=np.linalg.lstsq(X,d,rcond=None)[0]; r=d-X@w; se=(r.var(ddof=X.shape[1])*np.linalg.inv(X.T@X)[0,0])**.5
        print(a,b_,lab,f'{w[0]:+.4f} [{w[0]-1.96*se:+.3f},{w[0]+1.96*se:+.3f}]')
