import json,glob,os,collections
import numpy as np
D=os.path.dirname(os.path.abspath(__file__));R=D+'/research/batch/results/'
S=open(D+'/seeds.txt').read().split();N=open(D+'/neon.txt').read().split();T=open(D+'/seeds-tune.txt').read().split()
print('seeds',len(S),'same as #115',set(S)==set(N),'overlap tune',len(set(S)&set(T)))
def g(n,S=S):
    d={}
    for f in glob.glob(R+'glimpse-%s/games.csv'%n):
        for l in open(f): v=l.strip().split(',');assert v[0] not in d;d[v[0]]=float(v[1])
    assert set(d)==set(S),(n,len(d));return np.array([d[s] for s in S])
rng=np.random.default_rng(99);I=rng.integers(0,128,(20000,128))
def r(x):
    b=x[I].mean(1);return '%+.2f se %.2f [%+.2f,%+.2f]'%(x.mean(),x.std(ddof=1)/128**.5,*np.percentile(b,[2.5,97.5]))
G={n:g(n+'-?') for n in 'k6 k6d9 k8 k10 k14 k20 k30 k45 k70 k20w k70w'.split()}
p=None
for n,y in G.items():
    print(n,'%.2f'%y.mean(),'sd %.2f'%y.std(ddof=1),'best',y.min(),'<=170',(y<=170).sum(),'<=165',(y<=165).sum(),'vs k6',r(y-G['k6']),'| prev',r(y-p) if p is not None else '');p=y
print('k20w-k20',r(G['k20w']-G['k20']),'k70w-k70',r(G['k70w']-G['k70']))
K=np.array([6,8,10,14,20,30,45,70])
def half(m,end):
    t=m[0]-(m[0]-end)/2;i=int(np.argmax(m<=t));return K[i-1]+(K[i]-K[i-1])*(m[i-1]-t)/(m[i-1]-m[i])
M=np.array([G['k%d'%k] for k in K]);m=M.mean(1)
W=M.copy();W[4]=G['k20w']
for nm,A,e in [('w256 end',M,G['k70']),('w1024 end',W,G['k70w'])]:
    b=[half(A[:,i].mean(1),e[i].mean()) for i in I[:4000]];print('half',nm,'%.2f'%half(A.mean(1),e.mean()),np.percentile(b,[2.5,97.5]))
print('half end161.05','%.2f'%half(W.mean(1),161.05))
for t in ([.0,1.,2.]): # if K=6..14 also gained t from width
    x=W.mean(1).copy();x[:4]-=t;print('all short arms gain',t,'half','%.2f'%half(x,G['k70w'].mean()))
Z={}
for f in ('results','suffix_ablation'):
    for l in open(D+'/%s.jsonl'%f): q=json.loads(l);assert q['status']=='finish';Z.setdefault(q['arm'],{})[q['seed']]=float(q['pieces'])
Z={a:np.array([v[s] for s in S]) for a,v in Z.items()};print({a:round(v.mean(),2) for a,v in Z.items()})
for a,b in [('both','legal'),('piece','legal'),('both','piece'),('both_s6','legal'),('both_s6','both'),('both_p0','both')]: print(a,b,r(Z[a]-Z[b]))
print('k6-legal115',r(G['k6']-Z['legal']),'k10-both_s6',r(G['k10']-Z['both_s6']),'k10-k6d9',r(G['k10']-G['k6d9']))
a=(Z['both']-Z['legal'])-(G['k10']-G['k6']);b=Z['both']-Z['both_s6'];q=b[I].mean(1)/a[I].mean(1);print('gap',r(a),'explained %.2f'%(b.mean()/a.mean()),np.percentile(q,[2.5,97.5]),'left',r(a-b))
for f in sorted(glob.glob(R+'glimpse-tune-*')):
    n=os.path.basename(f)[8:]
    try: globals().setdefault('TT',{})[n]=g(n,T)
    except AssertionError as e: print(n,e)
for n,v in TT.items(): print(n,'%.2f'%v.mean(),r(v-TT['tune-dense-28x6']))
# pieces only: start the way at K6 D9 instead of K6 D0
for nm,A,e in [('w256',M,G['k70'].mean()),('w1024',W,G['k70w'].mean()),('161.05',W,161.05)]:
    x=A.mean(1).copy();x[0]=G['k6d9'].mean();print('pieces-only half',nm,'%.2f'%half(x,e))
