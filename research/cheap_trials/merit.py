"""merit.py TAB:ms ..  how well the gap seen in futures tells the true gap of the exam (48 futures, 8 locks, full follower), by class of V2 Wide's word.
C cov with the true gap, V own lasting variance, N noise of one future; told(n)=C^2/(V+N/n) variance of the true gap explained by n futures; and for equal time (500 ms a lock pair)"""
import sys,numpy as np
sys.path.insert(0,'/tmp/w/ref/research/headroom'); import words as w
B=w.measured('/tmp/w/d/main.csv')
def rd(p): return {(l.split('\t')[0],int(l.split('\t')[1])):[np.array(x.split(','),float) for x in l.rstrip('\n').split('\t')[2:]] for l in open(p)}
tabs=[(a.split(':')[0],float(a.split(':')[1])) for a in sys.argv[1:]]; R={p:rd(p) for p,_ in tabs}; keys=[b for b in B if all(b in r for r in R.values())]
print(len(keys),'boards')
def fit(T,use):
    P=[]
    for c in range(3):
        z=[]
        for b in use:
            s,x=B[b]
            if len(s)<2 or b not in T: continue
            t=T[b]
            for j in range(1,len(s)):
                if (s[j]>=.1)+(s[j]>=.4)==c and len(x[j])==48:
                    d=t[j]-t[0]
                    if abs(d.mean())<4: z.append((s[j],(x[j]-x[0]).mean(),(x[j]-x[0]).var(ddof=1)/48,d.mean(),d.var(ddof=1),len(d)))
        z=np.array(z); L=np.polyfit(z[:,0],z[:,1],1); M=np.polyfit(z[:,0],z[:,3],1); r=z[:,1]-np.polyval(L,z[:,0]); q=z[:,3]-np.polyval(M,z[:,0]); one=z[:,4].mean()
        P.append([*L,max((r**2-z[:,2]).mean(),1e-4),*M,(r*q).mean(),max((q**2).mean()-one/z[0,5],1e-3),one,len(z)])
    return P
if __name__=='__main__':
    for p,ms in tabs:
        P=fit(R[p],keys); print(f'{p:12} {ms:5.1f} ms',end='')
        for q in P[:3]:
            a,o,t,a4,o4,C,V,N,k=q; f=lambda n:1e3*C*C/(V+N/n); print(f' | n{k} C {C*1e3:5.1f} V {V*1e3:5.1f} N {N:.3f} told24 {f(24):5.2f} told(.5s) {f(250/ms):5.2f}',end='')
        print()
