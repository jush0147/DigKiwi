import numpy as np
w=np.fromfile('WORK/audit/110/narrow.bin','<f4').astype(float)
W=1<<15
T=[11264]*6+[W*11]*3+[7<<16]+[11264]*2+[7*512*11]*2+[7*128*16,64*16,1331*16,7168,7168,128*512,64*200,11264,11264,64*128]
print(len(w),sum(T),w.min(),w.max())
b=0;lo=hi=0
for k,t in enumerate(T):
    x=w[b:b+t]
    if t==7<<16:
        l=x.reshape(7,-1).min(1).sum();h=x.reshape(7,-1).max(1).sum()
    else: l,h=x.min(),x.max()
    lo+=l;hi+=h;b+=t
print('sum of per-table minima (loose bound)',lo,'maxima',hi)
