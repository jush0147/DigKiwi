import gzip,json,numpy as np
X='even/research/even/exam/'
E={}
for l in gzip.open(X+'prices.csv.gz','rt'):
    h,*r=l.strip().split('|')[0].split(';'); s,t=h.split(',')[:2]; E[s,int(t)]=[np.array(x.split(',')[1:],float)/1000 for x in r]
B={}
for l in gzip.open(X+'boards.tsv.gz','rt'):
    s,t,v,o=l.rstrip('\n').split('\t'); B[s,int(t)]=([tuple(float(y) if i==3 else int(y) for i,y in enumerate(x.split(','))) for x in v.split(';')],json.loads(o))
pc=lambda x: bin(x).count('1')
kinds={}
rows=[]
for k,(v,o) in B.items():
    g=o['garbage_rows']; c0=sum(r<<10*i for i,r in enumerate(o['rows'][g:])); n0=pc(c0)
    kind=['dig' if x[2] else 'put' if pc(x[0])==n0+4 else 'clear' for x in v]
    kinds[kind[0]]=kinds.get(kind[0],0)+1
    p=E.get(k)
    if not p or len(p)<2: continue
    for i in range(len(v)):
        for j in range(len(v)):
            if kind[i]=='dig' and kind[j]=='put' and (i==0 or j==0) and i<len(p) and j<len(p):
                n=min(len(p[i]),len(p[j])); d=p[i][:n]-p[j][:n]
                rows.append((k[0],g,v[j][3]-v[i][3],d.mean(),d.std()/n**.5,i==0,o['remaining']))
print(len(B),len(E),kinds)
R=np.array([(r[1],r[2],r[3],r[4],r[5]) for r in rows]); S=np.array([int(r[0]) for r in rows])
print(len(R),'pairs dig against put with the top lock in it')
def ci(m):
    s=np.unique(S[m],return_inverse=True)[1]; n=s.max()+1; a=np.bincount(s,R[m,2],n); b=np.bincount(s,minlength=n); w=np.random.default_rng(1).multinomial(n,np.ones(n)/n,8000); q=(w@a)/(w@b); return '%4d  dig costs more by %+.3f rows [%+.3f, %+.3f]'%(m.sum(),R[m,2].mean(),*np.percentile(q,[2.5,97.5]))
for lo,hi in [(-1,-.4),(-.4,-.2),(-.2,-.1),(-.1,-.03),(-.03,.03),(.03,.1),(.1,.2),(.2,.4),(.4,1)]:
    m=(R[:,1]>=lo)&(R[:,1]<hi); print('word of put minus word of dig %5.2f to %5.2f'%(lo,hi),ci(m) if m.sum()>4 else m.sum())
for g in range(3,10):
    m=(abs(R[:,1])<.1)&(R[:,0]==g); print('visible rows',g,ci(m) if m.sum()>4 else m.sum())
