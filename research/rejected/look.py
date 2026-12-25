import sys,numpy as np
rec=np.dtype([('cap','<u8'),('delta','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')])
for f in sys.argv[1:]:
    r=np.fromfile(f,rec); nan=np.isnan(r['delta']); idx=np.cumsum(nan)-nan; start=np.r_[0,np.flatnonzero(nan)[:-1]+1]; pos=np.arange(len(r))-start[idx]
    d=r['delta']; print(f,len(r),'chains',nan.sum()); 
    for j in range(6):
        x=d[(pos==j)&~nan]; print(j,len(x),'mean %.4f sd %.4f clipped %.4f'%(x.mean(),x.std(),(abs(x)>=4).mean()))
    for l in (.7,.9,1.):
        s=np.zeros(nan.sum()); 
        for j in range(6): m=(pos==j)&~nan; s[idx[m]]+=l**j*d[m]
        print('lambda',l,'target of the start: mean %.4f sd %.4f'%(s.mean(),s.std()))
