import csv,gzip,numpy as np
D='data/' # made by fetch.sh
T=[r for r in csv.reader(gzip.open(D+'three.csv.gz','rt'))][1:]; T=np.array([[int(x) for x in r] for r in T])
O=[r for r in csv.DictReader(gzip.open(D+'games.csv.gz','rt'))]
import json
inst={}
for l in gzip.open(D+'installed.jsonl.gz','rt'):
    r=json.loads(l); inst[int(r['seed'])]=r['pieces']
S={}
for l in open(D+'slow/all.csv'):
    v=l.strip().split(','); S.setdefault(int(v[1]),{})['p' if v[0]=='plain' else 's']=[float(x) for x in v[2:]]
r=np.random.default_rng(7)
def ci(d,q=2.5,B=20000):
    m=np.empty(B)
    for i in range(0,B,500): m[i:i+500]=d[r.integers(0,len(d),(500,len(d)))].mean(1)
    return d.mean(),*np.percentile(m,[q,100-q])
net,v2,w=T[:,1],T[:,2],T[:,3]
print('n',len(T),'unique seeds',len(set(T[:,0])),'means',net.mean(),v2.mean(),w.mean(),'min',net.min(),v2.min(),w.min())
print('wide-net 97.5%%: %.3f [%.3f, %.3f]'%ci(w-net,1.25)); print('v2-net 95%%: %.3f [%.3f, %.3f]'%ci(v2-net)); print('wide-net 95%%: %.3f [%.3f, %.3f]'%ci(w-net))
d=w-net; print('t-interval wide-net 95%%: +-%.3f; sd of diff %.2f'%(1.96*d.std(ddof=1)/len(d)**.5,d.std(ddof=1)))
old=[(int(q['seed']),int(q['base_locks']),int(q['sel_locks'])) for q in O]; K=[a for a in old if a[0] in inst]
i=np.array([inst[a[0]] for a in K]); s=np.array([a[2] for a in K]); b=np.array([a[1] for a in K])
print('old',len(O),'with installed',len(K),'installed mean %.3f fun_base %.3f sel %.3f'%(i.mean(),b.mean(),s.mean()),'installed==base',(i==b).mean())
print('pooled v2-net %.3f [%.3f, %.3f]'%ci(np.concatenate([v2-net,s-i])))
sp=np.array([S[k]['p'] for k in S]); ss=np.array([S[k]['s'] for k in S]); luck=lambda x:x[:,4:16].sum(1)/.54
print('slow n',len(sp),'seed overlap',len(set(S)&set(T[:,0]))+len(set(S)&set(inst)))
for f in (.7,0,1): print('slow-plain luck off %.1f: '%f+'%.3f [%.3f, %.3f]'%ci(ss[:,0]-sp[:,0]+f*(luck(ss)-luck(sp))))
give=np.array([int(q[2]) for q in csv.reader(open(D+'giveup.csv'))]); print('older build, restart study: n',len(give),'mean %.3f min %d'%(give.mean(),give.min()))
def table(name,allp):
    print('POOLED plain player,',name,'n',len(allp),'mean %.3f sd %.2f min %d'%(allp.mean(),allp.std(ddof=1),allp.min()))
    for t in (175,172,170,168,167,166,165,164):
        k=int((allp<=t).sum()); p=k/len(allp); print(' <=%d: %d = %.3f%% (+-%.3f)'%(t,k,100*p,100*(p*(1-p)/len(allp))**.5))
table('same build',np.concatenate([net,i,sp[:,0]])); table('with the older build',np.concatenate([net,i,sp[:,0],give]))
