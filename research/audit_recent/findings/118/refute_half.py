"""half.py D : how many boards hold half of played boards? Rank on 3 threads, cover the 4th (upper bound); own ranking (lower bound)"""
import sys, numpy as np
C=np.uint64(sum(1<<10*r for r in range(6)))
def canon(c):
    f=np.zeros_like(c)
    for x in range(10): f|=(c>>np.uint64(x)&C)<<np.uint64(9-x)
    return np.minimum(c,f)
for name,a in (('leaf',np.fromfile(sys.argv[1]+'/l1.bin','<u8')[::2]),('played',np.fromfile(sys.argv[1]+'/w1.bin','<u8'))):
    p=np.array_split(canon(a),4); out=[]
    for t in range(4):
        u,k=np.unique(np.concatenate(p[:t]+p[t+1:]),return_counts=True); o=u[np.argsort(-k,kind='stable')]
        q=np.isin(p[t],o).mean(); s=np.argsort(o); i=s[np.minimum(np.searchsorted(o[s],p[t]),len(o)-1)]
        r=np.sort(np.where(o[i]==p[t],i,len(o))); out.append(int(r[len(r)//2])+1)
    print(name,'held-out boards for half',out)
    k=np.sort(np.unique(canon(a),return_counts=True)[1])[::-1]; print(name,'own ranking, in-sample',np.searchsorted(k.cumsum(),len(a)/2)+1)
