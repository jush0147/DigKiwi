import sys,numpy as np
R=[l.split() for f in sys.argv[1:] for l in open(f)]
R=[r for r in R if len(r)==14]
N=['f32','q14','q14+p1000','bag','bag+grp','bag+grp+p1000']
m=lambda r,k:r[2+2*k]; t=lambda r,k:float(r[3+2*k])
print('locks',len(R),'games',len({r[0] for r in R}))
def c(a,b):
    v=[r for r in R if m(r,a)!='-' and m(r,b)!='-']; d=[r[:2] for r in v if m(r,a)!=m(r,b)]
    print(N[b],'vs',N[a],'locks',len(v),'different',len(d),'CPU ratio',round(sum(t(r,b) for r in v)/sum(t(r,a) for r in v),3),d[:6])
for a,b in [(4,5),(0,1),(1,2),(0,2),(1,3),(3,4),(0,3),(0,5)]: c(a,b)
