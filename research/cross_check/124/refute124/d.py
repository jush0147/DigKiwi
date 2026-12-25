import re
s=open('c.py').read().split("# rigorous")[0].replace('print','(lambda *a:None)')
exec(s); print=__builtins__.print
for k in (0,1,2):
  c=A[:,:,k]@W; print('exact P(setups>%d) d1<0 boards'%k,(c<-1e-9).sum(),'d1>0',(c>1e-9).sum())
q=0;bs=set()
for i in range(60):
  D={p:A[i,j] for j,p in enumerate(P)}
  for a,b in P:
    if abs(a-b)==1 and D[a,b][2]<1e-9:
      m=D[a,b][:3].sum()
      f=[D[a,c][:3].sum() for c in range(10) if abs(a-c)>=3];g=[D[c,b][:3].sum() for c in range(10) if abs(b-c)>=3]
      if m<sum(f)/len(f) and m<sum(g)/len(g): q+=1;bs.add(B[i])
print('exact adjacent pair below mean lower bound of far pairs (same first, and same second):',q,len(bs))
low=[i for i in range(60) if A[i,adj,2].max()<1e-9]; print('boards no cap on adjacent',len(low))
print('exact adj pairs',(A[:,adj,2]<1e-9).sum(),'any far pair higher',sum(A[i,j,:3].sum()<A[i,far,:3].sum(1).max() for i in range(60) for j in np.where(adj)[0] if A[i,j,2]<1e-9))
for t in(.02,.05,.1): print(t,[((A[:,:,k]@W)<-t).sum() for k in(0,1)], 'both<-t',(((A[:,:,0]@W)<-t)&((A[:,:,1]@W)<-t)).sum(),[((A[:,:,k]@W)>t).sum() for k in(0,1)])
