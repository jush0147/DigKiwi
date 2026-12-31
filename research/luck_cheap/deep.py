"""deep.py T NAME..   how well trials of a form (files NAME.0-3 of cheap_table BOTH=1) name the lock with the best price in 48 full futures"""
import sys,glob,gzip,numpy as np
T=float(sys.argv[1]); names=sys.argv[2:]; H={}
for f in sorted(glob.glob('/home/user/digkiwi-batch/research/batch/results/lucky-first-*/lucky.tsv.gz')):
    for l in gzip.open(f,'rt'):
        v=l.rstrip('\n').split('\t')
        if len(v)>5: H[v[0],v[1]]=(np.array([float(x.split(';')[0]) for x in v[4:]]),[np.array([float(y) for y in x.split(';')[4].split(',')])/1000 for x in v[4:]])
def pr(c,ax=-1):
    m=c.min(ax,keepdims=True); return (m-np.log(np.exp(-T*(c-m)).mean(ax,keepdims=True))/T).squeeze(ax) if T else c.mean(ax)
R={n:{tuple(l.split('\t')[:2]):np.array([[y.split(':') for y in x.split(',')] for x in l.rstrip('\n').split('\t')[2:]],float) for f in sorted(glob.glob(n+'.[0-3]')) for l in open(f)} for n in names}
keys=sorted(set.intersection(*[set(r) for r in R.values()])); seeds=sorted({k[0] for k in keys}); rng=np.random.default_rng(1)
cl=lambda w:int(w>=.1)+int(w>=.4)
truth={}
for k in keys:
    w,c=H[k]; truth[k]=(w,np.array([pr(c[i][:min(len(c[0]),len(c[i]))])-pr(c[0][:min(len(c[0]),len(c[i]))]) for i in range(len(w))]),np.array([len(x) for x in c]))
S=np.array([seeds.index(k[0]) for k in keys]); m=len(seeds); W=rng.multinomial(m,np.ones(m)/m,4000); N=np.bincount(S,minlength=m); share=4646/6456
fold=[{s:i%5 for i,s in enumerate(rng.permutation(m))} for _ in range(4)]
def ci(g): r=W@np.bincount(S,g,m)/(W@N); return tuple(share*x for x in (g.mean(),*np.percentile(r,[2.5,97.5])))
print(len(keys),'boards',m,'seeds, T',T); out={}
for n in names:
    F=min(v.shape[1] for v in R[n].values())
    for q in [x for x in (12,24,48,96,192,384) if x<=F]:
        parts=max(1,min(4,F//q)); g=np.zeros(len(keys)); X=[]
        for r in range(parts):
            for j,k in enumerate(keys):
                w,t,l=truth[k]; c=R[n][k][:,r*q:(r+1)*q]; a=c[:,:,0].mean(1); b=pr(c[:,:,1])
                for i in range(1,len(w)): X.append((r,j,i,cl(w[i]),1,w[i],a[i]-a[0],b[i]-b[0],t[i],l[i]))
        X=np.array(X); ok=(X[:,9]>=48)&(abs(X[:,6])<4); expl=0
        for fo in fold:
            fd=np.array([fo[S[int(j)]] for j in X[:,1]]); p=np.zeros(len(X)); u=slice(4,8) if T else slice(4,7)
            for f in range(5):
                for c in range(3):
                    tr=ok&(fd!=f)&(X[:,3]==c); te=(fd==f)&(X[:,3]==c); p[te]=X[te][:,u]@np.linalg.lstsq(X[tr][:,u],X[tr][:,8],rcond=None)[0]
            best={}
            for x,y in zip(X,p):
                z=best.setdefault((x[0],x[1]),(0.,0.)); 
                if y<z[0]: best[x[0],x[1]]=(y,x[8])
            for (r,j),(y,t) in best.items(): g[int(j)]-=t/parts/len(fold)*100/.535
            expl+=np.mean([np.cov(p[ok&(X[:,3]==c)],X[ok&(X[:,3]==c),8])[0,1] for c in range(3)])/len(fold)
        out[n,q]=g; print(f'{n:8} {q:4} futures: '+'%+.2f%% [%+.2f, %+.2f]'%ci(g),f' explained {1e3*expl:.2f}')
import json; J=json.load(open('luck.json')); a=('Luck',0); out={a:np.array([J['lr'][f'{k[0]}|{int(k[1])}'][0 if T else 1] for k in keys]),**out}; print('Luck itself: %+.2f%% [%+.2f, %+.2f]'%ci(out[a])); ks=list(out)
for b in ks[1:]: print(f'{b} minus {a}: '+'%+.2f%% [%+.2f, %+.2f]'%ci(out[b]-out[a]))
