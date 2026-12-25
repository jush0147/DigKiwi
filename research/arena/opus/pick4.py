import re,time
s=open('pick.py').read().split("if __name__")[0]
s=s.replace("160,112,180]; O=[sum(S[:i]) for i in range(32)]","160,112,180,128,96,16,14,32,32,48,48,112,64,8]; O=[sum(S[:i]) for i in range(len(S)+1)]").replace("row cells x gaps'.split","row cells x gaps,work,work pairs,load,cave rows x lid,hold gain,bag gain,hold level,bag level,gain by piece,gains together,O and I'.split")
exec(s); t=time.time(); print(N,'all %.1f'%score(range(len(S))),flush=True); got=[37,12,38,0,5,16]; v=score(got)
while time.time()-t<900 and sum(S[g] for g in got)<2300:
    r=[(score(got+[g]),g) for g in range(len(S)) if g not in got and S[g]<=900]
    b=max(r,key=lambda x:(x[0]-v)/(S[x[1]]+90)); v,g=b; got.append(g); print('%3.0f s + %-24s %4d, bytes about %4d: %.1f'%(time.time()-t,NAMES[g],S[g],sum(S[i]+90 for i in got),v),flush=True)
