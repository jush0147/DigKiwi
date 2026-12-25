import subprocess, concurrent.futures as cf, time, sys
A='../arena/arena-m'; t=time.time(); most=float(sys.argv[2]); keep=int(sys.argv[1]); must={14,15}
def fit(c):
    o=subprocess.run([A,'fit','opus_mix',','.join('0' if x==0 else '%.4f'%x for x in c),'small.bin+dense.bin','500'],capture_output=True,text=True).stdout.splitlines()[4]
    return float(o.split('says, ')[1].split('%')[0]),[float(x) for x in o.split('constants ')[1].split(',')]
c=[.0125,.357,.0645,.3259,.181,.0665,.0573,.0161,.2056,-.0541,.1504,.0182,-.0983,-.0436,.4226,.4515,.3128,.2426]
if len(sys.argv)>3: c=[float(x) for x in sys.argv[3].split(',')]
v,c=fit(c); print('all %.1f'%v,flush=True)
with cf.ThreadPoolExecutor(3) as ex:
    while sum(x!=0 for x in c)>keep and time.time()-t<most:
        on=[i for i in range(18) if c[i]!=0 and i not in must]; r=list(ex.map(lambda i:fit([0 if j==i else x for j,x in enumerate(c)]),on)); b=max(range(len(on)),key=lambda j:r[j][0]); v,c=r[b]
        print('%3.0f s without %2d: %.1f'%(time.time()-t,on[b],v),flush=True)
print(','.join('0' if x==0 else '%.4f'%x for x in c))
