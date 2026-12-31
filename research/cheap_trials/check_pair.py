"""pair.py DIR A,A.. B,B..  second minus first on the check boards"""
import sys,numpy as np
sys.path.insert(0,'/tmp/w/ref/research/headroom'); sys.argv_=sys.argv
import words as w, hidden
S='/tmp/w/c/'; W=w.words([S+'cwords.tsv']); B=hidden.measured(S+'check.csv')
def order(k): a=np.nan_to_num(W[k]['a192'],nan=99.); i=np.argsort(a,kind='stable'); return [int(j) for j in i if a[j]-a[i[0]]<=1.]
def rd(p): return {(l.split('\t')[0],int(l.split('\t')[1])):int(l.split('\t')[2]) for i in range(4) for l in open(f'{S}{p}{i}')}
A,C=rd(sys.argv[1]),rd(sys.argv[2]); ks=[k for k in A if k in C]
def g(k,j):
    i=order(k); a,b=B[k][1][i[0]],B[k][1][i[j]]; m=min(len(a),len(b)); return (a[:m]-b[:m]).mean()
x=np.array([g(k,C[k])-g(k,A[k]) for k in ks]); at,K,R=w.weigh([k[0] for k in ks],4000); v=np.array(w.ratio(x,np.ones(len(x)),at,K,R))*100/w.PACE*1528/2003
print(f'{sys.argv[2]} minus {sys.argv[1]}: {v[0]:+.2f}% [{v[1]:+.2f}, {v[2]:+.2f}], another choice on {np.mean([A[k]!=C[k] for k in ks])*100:.1f}% of {len(ks)}')
