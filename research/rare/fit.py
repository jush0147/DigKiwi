import numpy as np,sys,glob
x=np.array([list(map(float,l.split(','))) for f in glob.glob(sys.argv[1]) for l in open(f)])
x=x[(x[:,1]<999)&~np.isnan(x[:,4])]
y=x[:,1]-x[:,2]; R,c=x[:,3],x[:,4]
print('games',len(set(x[:,0])),'mean',np.mean([x[x[:,0]==s][0,1] for s in set(x[:,0])]))
A=np.c_[np.ones(len(x)),R,c]; w=1/np.sqrt(4+.2*R)
for _ in range(20):
    b=np.linalg.lstsq(A*w[:,None],y*w,rcond=None)[0]; e=y-A@b
    v=np.linalg.lstsq(np.c_[np.ones(len(x)),R]*w[:,None]**2,e*e*w**2,rcond=None)[0]; w=1/np.sqrt(np.maximum(v[0]+v[1]*R,.3))
print('FIT %.3f,%.4f,%.3f,%.3f,%.4f'%(*b,max(v[0],.1)**.5,v[1]**.5))
for lo in range(0,100,20):
    m=(R>lo)&(R<=lo+20); print(lo,'bias %.2f sd %.2f model %.2f'%(e[m].mean(),e[m].std(),np.sqrt(v[0]+v[1]*R[m].mean())), 'corr with cost %.2f'%np.corrcoef(c[m],y[m]-b[1]*R[m])[0,1])
