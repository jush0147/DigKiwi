import glob,os,numpy as np
rd=lambda fs:np.array([[float(v) for v in open(f).read().strip().split(',')][5:] for f in fs])
R='w139/research/rare/'
D=rd([p for s in open(R+'odds/seeds.txt') if os.path.exists(p:=R+f'odds/{s.split()[-1]}.txt')])
C=rd(sorted(glob.glob(R+'plain/C/*.txt')))
A=rd(sorted(glob.glob('w138/research/rare/depth/plain/[0-9]*.txt')));N=rd(sorted(glob.glob('w138/research/rare/depth/narrow/[0-9]*.txt')))
p=D[:,20].mean();yr=365*86400
print(len(D),len(C),len(A),len(N),p)
base=10.8/.777
for n,T,k in(('score rule',10.8,.777),('.78',10.8,.78),('159-tuned rule',10.7,.852),('perfect, 10s floor',10,1),('5s floor rule',6,.685),('perfect 5s',5,1),('Bound',31.8,1),('Bound161',32.6,1),('never quit',42.8,1),('never161',43.2,1)):
  print(f'{n:20s} {T/k:6.2f}s/hit-eq  {T/k/p/yr:6.1f} yr  gain {base/(T/k):.2f}')
L=np.log(np.r_[p,A.mean(0)[16:21],C.mean(0)[19:21]])
x=lambda n:np.interp(np.log(n),L,np.arange(8),right=np.nan)
need=10.8/(30*86400*.78);X=x(need)
print('shift',X,'perfect rule shift',x(10/(30*86400)),'Bound',x(32.6/(30*86400)),'never',x(43.2/(30*86400)))
rng=np.random.default_rng(3);b=lambda Y:Y[rng.integers(0,len(Y),(20000,len(Y)))].mean(1)
a,n=b(A),b(N)
for t in(158,159,160,161):
  i=t-141; r=N.mean(0)[i]/A.mean(0)[i]; rb=n[:,i]/a[:,i]
  for nm,s in(('slope 1.07',1.07),):
    e=np.log(r)/(s*.86);eb=np.log(rb)/(s*.86);q=np.percentile(eb,[2.5,97.5])
    print(t,'ratio %.2f'%r,'log efficiency %.2f'%e,q,'mean needed',184.3-X/e,[184.3-X/v if v>0 else 'none' for v in q])
i=19;s=np.log(A.mean(0)[20]/A.mean(0)[19])*.86;e=np.log(N.mean(0)[i]/A.mean(0)[i])/s
eb=np.log(n[:,i]/a[:,i])/(np.log(a[:,20]/a[:,19])*.86);print('own local slope t=160',e,np.percentile(eb,[2.5,97.5]))
# pooled R158-160 from published pooled output
for r,lo,hi in((1.96,1.14,3.69),(1.69,1.13,2.58),(1.78,1.36,2.34)):
  f=lambda v:np.log(v)/(1.07*.86);print('pooled',r,[round(f(v),2) for v in(r,lo,hi)],[round(184.3-X/f(v),1) for v in(r,lo,hi)])
