"""Read raw 2x2 blocks directly from Opus's pinned git object. Python stdlib only."""
from fractions import Fraction as F
import csv
import hashlib
import subprocess
import statistics as stat
import math

sha='a58a3682d04da79df3cb6cf9db0ff86c7d4cfd5f'
digest=hashlib.sha256()
def read(path):
    b=subprocess.check_output(['git','show',sha+':research/luck/'+path])
    digest.update(b)
    return b.decode().splitlines()

def blocks():
    seen=set()
    for line in read('cross.txt'):
        policy,seed,n=line.split()
        assert policy=='kite' and seed not in seen and n=='50'
        seen.add(seed)
        data=read('results/cross/kite-'+seed+'.csv')
        assert len(data)==50
        for j,row in enumerate(csv.reader(data)):
            k,a,b,c,d=map(int,row)
            assert j==k
            yield (a,b,c,d)
    assert len(seen)==80

def score(name,rows,reference=False):
    n=len(rows)
    # a,b share pieces. a,c share holes. Work with four times each component.
    terms=[]
    for a,b,c,d in rows:
        i=(a-b-c+d)**2
        p=(a-c)**2+(b-d)**2-i
        h=(a-b)**2+(c-d)**2-i
        t=(a-d)**2+(b-c)**2
        assert h+p+i==t
        terms.append((h,p,i,t))
    H,P,I,T=map(sum,zip(*terms))
    print(name,'blocks',n,'sum x4 (H,P,I,T)',H,P,I,T)
    if reference:
        y=[u for v in rows for u in v]
        m=F(sum(y),4*n)
        v=F(sum(u*u for u in y),4*n)-m*m
        # Same-factor pair covariance = pooled variance minus semivariance.
        ph=1-F(P+I,4*n)/v
        pp=1-F(H+I,4*n)/v
        print(' pooled mean %.5f sd %.5f H,P,I %% %.4f %.4f %.4f'%
              (m,math.sqrt(v),100*ph,100*pp,100*(1-ph-pp)))
        if n==3988:assert [round(float(f*100),1) for f in (ph,pp,1-ph-pp)]==[4.2,0.9,94.9]
    for j,num in enumerate([H,P,I]):
        # Use per-block linearized SE for all rows.
        f=num/T
        se=stat.stdev((r[j]-f*r[3]) for r in terms)*math.sqrt(n)/T
        print(' %s contrast %% %.4f [%.4f, %.4f]'%('HPI'[j],100*f,100*(f-1.96*se),100*(f+1.96*se)))

if __name__=='__main__':
    data=list(blocks())
    print(sha,'SHA256 manifest+csv in order',digest.hexdigest())
    complete=[r for r in data if max(r)<999]
    print('blocks',len(data),'excluded',len(data)-len(complete),'sentinels',sum(x==999 for r in data for x in r))
    assert len(data)==4000 and len(complete)==3988
    score('first', [r for r in data[:400] if max(r)<999],True)
    score('complete',complete,True)
    for limit in [220,999]:
        score('cost capped '+str(limit),[tuple(min(limit,x) for x in r) for r in data],True)
    score('at most 185',[tuple(int(x<=185) for x in r) for r in data],True)
