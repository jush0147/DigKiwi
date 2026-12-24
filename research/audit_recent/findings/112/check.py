import csv,glob,math,re,collections
B='WORK/audit/112/research/'
S=B+'legal_limit/small/'
# cap effect for the same imperfect judges
for g in('iIVO','IVTO','VOJL'):
    best=float(open(S+f'c-{g}.txt').readline().split('rate ')[1].split()[0])
    c={};x=None
    for l in open(S+f'c-{g}.txt'):
        r=l.strip().split(',')
        if r[0] in('flux','rich') and len(r)>9:c[r[0],int(r[1])]=float(r[8])
        if r[0]=='exact' and float(r[3])>0:x=float(r[8])
    w={}
    for l in open(S+f'w-{g}.txt'):
        r=l.strip().split(',')
        if r[0] in('flux','rich'):w[r[0],int(r[1])]=float(r[4])-100   # widest is last
    print(g,'exact judge cap bias',x,'| capped - uncapped for real judges:',{k:(c[k],round(w[k],2),round(c[k]-w[k],2)) for k in w})

# headline table, recomputed
A={'16:9:0:0:0:0:0:30':1,'16:9:0:2:16:0:0:30':2,'16:9:0:3:16:0:0:30':3}
F=collections.defaultdict(dict)
for f in glob.glob(B+'batch/results/wall-*/wall.csv'):
    for r in csv.reader(open(f)):F[r[0],A[r[1]],int(r[2])][int(r[3])]=float(r[5])
m=lambda d:sum(d.values())/len(d)
import numpy as np
cols=[(n,a) for n in('a2.bin','small.bin+big.bin','small.bin+deep.bin') for a in(1,2,3)]
D=[np.loadtxt(f,delimiter=',')[:300] for f in sorted(glob.glob(B+'batch/results/doubt-*/9*.csv'))]
print('doubt runs',len(D),{len(x) for x in D})
rng=np.random.default_rng(0)
for i,k in enumerate(cols):
    X=np.stack([x[:,3*i] for x in D]);X=X-X.mean();d=(X*X).mean()+2*sum((X[:,q:]*X[:,:-q]).mean() for q in range(1,9))
    l=np.mean([(x[:,3*i+1]+x[:,3*i+2])**2 for x in D]);w=[w for w in(20,60,180) if (*k,w) in F];v=[m(F[(*k,x)]) for x in w];e=''
    if len(v)==3:
        T=np.array([[F[(*k,x)][s] for x in w] for s in sorted(F[(*k,20)])]);aitken=lambda v:v[2]-(v[2]-v[1])**2/((v[2]-v[1])-(v[1]-v[0]))
        bs=np.array([T[rng.integers(0,40,40)].mean(0) for _ in range(4000)]);q=(bs[:,2]-bs[:,1])/(bs[:,1]-bs[:,0]);ok=(q>0)&(q<.9)
        e=(round(aitken(v),1),np.round(np.percentile([aitken(b) for b in bs[ok]],[2.5,97.5]),1),'usable',ok.mean())
    print(k,'u %.3f'%(d/(d+l)),np.round(v,2),e)
# fan 3 (published) against fan 10 (own runs), judge 1 of a2
G=collections.defaultdict(dict)
for r in csv.reader(open(B+'../fan10.csv')):G[int(r[1])][int(r[2])]=float(r[4])
for w,g in G.items():
    d=np.array([g[s]-F['a2.bin',1,w][s] for s in g]);print('fan 10 - fan 3, width',w,len(d),np.round(d,2),'mean %.2f se %.2f'%(d.mean(),d.std(ddof=1)/len(d)**.5 if len(d)>1 else 0))
