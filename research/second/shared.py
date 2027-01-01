import sys, numpy as np
A=[]
for l in open(sys.argv[1]):
    s,t,*x=l.rstrip('\n').split('\t')
    if x==['none']: continue
    r={}
    for y in x: k,v=y.split('='); j,n=k.split(':'); r[int(j),n]=np.array(v.split(','),float)
    k=max(j for j,_ in r)+1; z=min(range(k),key=lambda j:r[j,'word'][0])
    for j in range(k):
        if j!=z: f=lambda n:r[j,n]-r[z,n]; A.append((r[j,'word'][0]-r[z,'word'][0],f('off'),f('in'),f('behind')))
n=len(A[0][1]); print(len(A),'locks,',n,'futures')
c=lambda x:x-x.mean(); H=np.concatenate([c((a[1]+a[2])/2) for a in A]); O=np.concatenate([c(a[1]) for a in A]); I=np.concatenate([c(a[2]) for a in A]); B=np.concatenate([c(a[3]) for a in A]); N=len(A)*(n-1)
sd=lambda x:(x@x/N)**.5
print('sd of a gap: whole %.3f, half %.3f, behind %.3f'%(sd(O),sd(H),sd(B)),'; half with behind: r %.3f, best share %.3f, left %.3f'%(np.corrcoef(H,B)[0,1],H@B/(B@B),sd(H-B*(H@B/(B@B)))))
X=np.stack([O-I,B],1); b=np.linalg.lstsq(X,I,rcond=None)[0]; print('free shares of (luck, behind):',-b[0],b[1],'left %.3f'%sd(I-X@b), ' variance against half: %.2f'%((sd(H)/sd(I-X@b))**2), 'against whole %.2f'%((sd(O)/sd(I-X@b))**2))
for lo,hi in ((0,.1),(.1,.4),(.4,1.1)):
    a=[x for x in A if lo<=x[0]<hi]
    if a: H=np.concatenate([c((x[1]+x[2])/2) for x in a]); B=np.concatenate([c(x[3]) for x in a]); print(f'  word {lo} to {hi}: {len(a)} locks, r {np.corrcoef(H,B)[0,1]:.3f}, share {H@B/(B@B):.3f}')
