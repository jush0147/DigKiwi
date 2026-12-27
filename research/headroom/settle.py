"""settle.py DIR   Is a play-out worth less where little garbage is in sight at its end? DIR: dig.tsv (boards) and s.d/*.tsv (headroom_settle)."""
import sys,glob,json,numpy as np
S=sys.argv[1].rstrip('/')+'/'; G={};D={}
for l in open(S+'dig.tsv'): s,t,v,o=l.rstrip('\n').split('\t'); G[s,t]=json.loads(o)['garbage_rows']; x=[y.split(',') for y in v.split(';')]; D[s,t]=int(x[1][2])-int(x[0][2])
A=[]
for f in glob.glob(S+'s.d/*.tsv'):
    for l in open(f):
        s,t,*r=l.rstrip('\n').split('\t'); z=np.array([[[list(map(float,c.split(','))) for c in q.split('/')] for q in y.split(';')] for y in r]); A.append((s,G[s,t],D[s,t],z))
print(len(A),'boards'); w=np.array([a[0] for a in A]); g=np.array([a[1] for a in A]); d=np.array([a[2] for a in A]); Z=np.array([a[3] for a in A])   # board, lock, future, stop, 3
Z[...,:2]/=1000
print('price in sight less price with nine rows, by rows in sight at the stop')
for r in range(3,10): m=Z[...,2]==r; b=(Z[...,0]-Z[...,1])[m]; print(' ',r,m.sum(),'%+.3f'%b.mean() if len(b) else '')
print('rows in sight after 8 locks: digging lock',np.bincount(np.concatenate([Z[i,1 if d[i]>0 else 0,:,8,2] for i in range(len(A))]).astype(int),minlength=10)[3:],' other',np.bincount(np.concatenate([Z[i,0 if d[i]>0 else 1,:,8,2] for i in range(len(A))]).astype(int),minlength=10)[3:])
gap=(Z[:,1]-Z[:,0]).mean(1)*d[:,None,None]     # digging lock against the other: board, stop, 3
u,at=np.unique(w,return_inverse=True); r=np.random.default_rng(0)
def ci(x,m):
    B=[]; 
    for _ in range(2000): c=np.bincount(r.integers(0,len(u),len(u)),minlength=len(u))[at][m]; B.append((c*x[m]).sum()/max(1,c.sum()))
    return '%+.4f [%+.4f, %+.4f]'%(x[m].mean(),*np.percentile(B,[2.5,97.5]))
for name,m in (('g<=6',g<=6),('g>=7',g>=7)):
    print(name,m.sum(),'boards; digging lock less the other')
    for s in (0,1,2,4,6,8): print(f'  after {s} locks: in sight {ci(gap[:,s,0],m)}   nine rows {ci(gap[:,s,1],m)}   difference {ci(gap[:,s,0]-gap[:,s,1],m)}')
h=np.maximum(0,8-g); q=gap[:,8,0]-gap[:,8,1]; print('part of beta that is the price at the stop, rows a hidden row:',(q*h).sum()/(h*h).sum())
