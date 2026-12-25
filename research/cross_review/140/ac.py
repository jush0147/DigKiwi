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
A={l.split(',')[0]:int(l.split(',')[3]) for l in open('accel.csv')}
a=np.array([A[s] for s in S]);b=np.array([P['dense'][s][0] for s in S]);x=np.array([new[s][0] for s in S])
print(len(A),'all same',np.mean([A[s]==P['dense'][s][0] for s in seeds]),'473 same',(a==b).sum(),(a-b).mean())
d=x-a;s=d.std(ddof=1);print('early-accel raw',d.mean(),d.mean()-s*rad(473),d.mean()+s*rad(473))
