import sys; sys.path.insert(0,'../elsewhere')
from nets import *
E='/home/user/digkiwi-batch/research/batch/results/errors-0/errors.csv'
# rows of err11-boards in order; index the same way as data()
D0='/home/user/digkiwi-arena/research/arena/opus/err11-boards.csv.gz'
T=np.loadtxt(sys.argv[1],delimiter=','); r=T.shape[1]//2; key={}
bl=[l.split(',')[:10] for l in gzip.open(D0,'rt')]
one={(v[0],v[1]) for v in bl if bin(int(float(v[5]))).count('1')==1}; b={}
for i,v in enumerate(bl[:len(T)]): b.setdefault((v[0],v[1]),[]).append(i)
y={}
for l in open(E):
    v=l.split(',')
    if len(v)==9: y.setdefault((v[0],v[1]),[]).append([float(x) for x in v[2:]])
k=[q for q in y if len(y[q])==4 and q not in one and q in b and len(b[q])==4]
Y=np.array([y[q] for q in k]); A=np.array([[T[i] for i in b[q]] for q in k]); n=len(k); print(n,'decisions')
P=list(itertools.combinations(range(4),2)); pr=lambda a:np.stack([a[:,i]-a[:,j] for i,j in P],1); p1,p2=pr(Y[:,:,-2]),pr(Y[:,:,-1]); v0=Y[:,:,0]
rng=np.random.default_rng(1); I=rng.integers(0,n,(1000,n))
print('true spread^2',(p1*p2).mean()/2); 
def ci(e): m=e[I].mean(1); return '%.4f [%.4f, %.4f]'%(e.mean(),np.percentile(m,2.5),np.percentile(m,97.5))
d=pr(v0); print('the network itself',ci(((d-p1)*(d-p2)).mean(1)/2))
for j in range(r):
    a1,a2=pr(v0+A[:,:,j]),pr(v0+A[:,:,r+j])
    e=((a1-p1)*(a2-p2)+(a1-p2)*(a2-p1)).mean(1)/4; s=((a1+a2)*(p1+p2)/4).sum()/(a1*a2).sum(); print('after %d reveals'%(j+1),ci(e),'said spread^2 %.4f slope %.3f'%((a1*a2).mean()/2,s))
