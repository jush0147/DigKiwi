import numpy as np,gzip
r=np.random.default_rng(5)
def load(f):
    G={}
    for l in (gzip.open(f,'rt') if f.endswith('gz') else open(f)):
        v=l.strip().split(',')
        if v[1]!='start' and len(v)>14: G.setdefault(v[0],{})[v[1].split(':')[0]+('+leave' if v[1].endswith('+leave') else '')]=float(v[-1])
    return G
A=load('data/near.csv.gz'); S=load('data/leave-split.csv'); C=load('data/leave-console-165.csv')
def ci(x,f=np.mean): W=r.integers(0,len(x),(20000,len(x))); q=x[W].mean(1); return x.mean(),*np.percentile(q,[2.5,97.5])
for n,G in (('#285 follow-up',A),('#330 B',S),('#330 C',C)):
    for k in ('plain','price','plain+leave','price+leave'):
        v=np.array([g[k] for g in G.values() if k in g])
        if len(v): print(n,k,len(v),'%.3e [%.3e, %.3e]'%ci(v))
pl=np.concatenate([[g['plain'] for g in G.values()] for G in (A,S,C)]); pr=np.concatenate([[g['price'] for g in G.values()] for G in (A,S,C)])
print('all plain',len(pl),'%.3e [%.3e, %.3e]'%ci(pl)); W=r.integers(0,len(pl),(20000,len(pl))); q=pr[W].mean(1)/pl[W].mean(1); print('all price/plain %.2f [%.2f, %.2f]'%(pr.mean()/pl.mean(),*np.percentile(q,[2.5,97.5])))
for n,G,t in (('B',S,12.5),('C',C,13.4)):
    v=np.array([g['price+leave'] for g in G.values()]); m,lo,hi=ci(v); print(n,'hours per <=165, Luck+leave, %.1f s a try: %.1f [%.1f, %.1f]; with the measured round 9.0 s (5 s gap): not comparable'%(t,t/m/3600,t/hi/3600,t/lo/3600))
w=[[],[]]
for l in open('data/whole.csv'):
    v=l.strip().split(',')
    if v[1]!='start': w[v[1].startswith('early')].append(float(v[11]))
    elif len(w)==2: w.append(float(v[11]))
print('referee at lock 90: plain %.3e [%.3e, %.3e]'%ci(np.array(w[0])),'early %.3e'%np.mean(w[1])); print('referee/direct %.2f'%(np.mean(w[0])/pl.mean()))
neon=np.array([1.246663e-4,0,1.205433e-4,0,2.249191e-4,0,4.362808e-5,0,1.101747e-5,1.679257e-4,6.435698e-6,4.525156e-5,1.951265e-4,0,0,0]); print('Neon SMC %.3e [%.3e, %.3e], t-se %.1e'%(*ci(neon),neon.std(ddof=1)/4))
d=pl.mean(); print('direct minus Neon in Neon s.e.: %.2f'%((d-neon.mean())/(neon.std(ddof=1)/4))); print('expected <=165 in 13227 real games',13227*d,'seen 3')
