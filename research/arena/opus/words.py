import torch, time, sys
from pick import *
F={}
def col(name,g,f):
    v=torch.zeros(K,dtype=torch.float64)
    for i in range(S[g]): v[O[g]+i]=f(i)
    F[name]=v
bit=lambda p,i:p>>i&1
# 3x2 patches: bits 0..2 row y, 3..5 row y+1, the middle one is the column itself.
P={'full':lambda p:bit(p,1),'edge':lambda p:bit(p,1)!=bit(p,2),'roof':lambda p:(not bit(p,1)) and bit(p,4),'slot':lambda p:(not bit(p,1)) and bit(p,0) and bit(p,2),
 'open slot':lambda p:(not bit(p,1)) and bit(p,0) and bit(p,2) and not bit(p,4),'deep slot':lambda p:(not bit(p,1)) and (not bit(p,4)) and p&0b101101==0b101101,'pair slot':lambda p:0.5*((not bit(p,1)) and (bit(p,0)!=bit(p,2))),
 'spike':lambda p:bit(p,4) and not bit(p,3) and not bit(p,5),'peak':lambda p:bit(p,1) and not bit(p,0) and not bit(p,2),'wide roof':lambda p:(not bit(p,1)) and (not bit(p,2)) and bit(p,4) and bit(p,5),'stair':lambda p:bit(p,1) and (not bit(p,2)) and bit(p,4),
 'flat':lambda p:bit(p,1) and bit(p,2) and not bit(p,4) and not bit(p,5),'floor':lambda p:not bit(p,1) and not bit(p,2) and not bit(p,0) and not bit(p,4)}
for n,q in P.items():
    for y in range(4): col('%s, row %d'%(n,y),16,lambda i:float(i//64==y and bool(q(i%64)))*(0.5 if n=='pair slot' else 1))
    col('%s, all rows'%n,16,lambda i:float(bool(q(i%64)))); col('%s, by depth'%n,16,lambda i:float(bool(q(i%64)))/(1+i//64))
hi=lambda c:c.bit_length()
for h in range(4):
    for n,q in {'height':hi,'cells':lambda c:bin(c).count('1'),'blocks':lambda c:bin(c&~(c<<1)).count('1'),'covered':lambda c:c>0,'gap':lambda c:hi(c)-bin(c).count('1'),'more than one':lambda c:max(hi(c)-1,0),'square':lambda c:hi(c)**2}.items(): col('%s above hole %d'%(n,h),5,lambda i:float(i//32==h)*float(q(i%32)))
a=lambda i:(i//25,i//5%5,i%5)
col('holes 0 and 1 open',6,lambda i:float(a(i)[0]==0 and a(i)[1]==0)); col('holes 0 and 1 closed',6,lambda i:float(a(i)[0]>0 and a(i)[1]>0)); col('heights 0 x 1',6,lambda i:float(a(i)[0]*a(i)[1])); col('higher of holes 0, 1',6,lambda i:float(max(a(i)[:2]))); col('hole 1 lower or same',6,lambda i:float(a(i)[1]<=a(i)[0]))
col('Hold digs',2,lambda i:float(i%2)); col('chance to dig',2,lambda i:(i//2)/8); col('no way to dig',2,lambda i:float(i==0)); col('chance without Hold',2,lambda i:(i//2)/8*(1-i%2)); col('pieces that dig',4,lambda i:1.)
col('covered cells',7,lambda i:float(i//5)); col('any covered',7,lambda i:float(i//5>0)); col('covered x height 0',7,lambda i:float((i//5)*(i%5)))
col('tallest',12,float); col('tallest squared',12,lambda i:float(i*i)); col('tallest over 3',12,lambda i:float(max(i-3,0))); col('cells',13,float); col('cells squared',13,lambda i:float(i*i))
col('steps',14,lambda i:float(abs(i-5))); col('steps over 1',14,lambda i:float(max(abs(i-5)-1,0))); col('steps over 2',14,lambda i:float(max(abs(i-5)-2,0)))
for k,n in enumerate(('0-1','1-2','2-3','0-2')):
    for d in range(3): col('holes %s apart %d'%(n,d),15,lambda i:float(i//11==k and i%11==d))
    col('distance %s'%n,15,lambda i:float(i%11 if i//11==k and i%11<10 else 3.3 if i//11==k else 0))
for p,n in enumerate('IOTSZJL'):
    col('Hold '+n,0,lambda i:float(i==p)); col('Hold %s, hole 0 closed'%n,26,lambda i:float(i//16==p and i//4%4>0)); col('Hold %s, hole 0 open'%n,26,lambda i:float(i//16==p and i//4%4==0)); col('Hold %s, height 1'%n,26,lambda i:float(i%4 if i//16==p else 0))
col('Hold S or Z',0,lambda i:float(i in(3,4))); col('Hold O S Z',0,lambda i:float(i in(1,3,4))); col('Hold I',0,lambda i:float(i==0))
for y in range(4): col('gaps, row %d'%y,10,lambda i:float(i%6 if i//6==y else 0)); col('cells, row %d'%y,11,lambda i:float(i%10 if i//10==y else 0)); col('nearly full, row %d'%y,11,lambda i:float(i//10==y and i%10>=8)); col('empty, row %d'%y,11,lambda i:float(i==10*y))
if __name__=='__main__':
    t=time.time(); names=list(F); M=torch.zeros(K,len(names)+129,dtype=torch.float64); M[:,:len(names)]=torch.stack([F[n] for n in names],1); M[[ONE]+list(range(N+1,K)),torch.arange(len(names),len(names)+129)]=1; n=len(names); Z=lambda G:(lambda W:W.T@G@W)(torch.block_diag(M,torch.ones(1,1,dtype=torch.float64)))
    H1,H2=Z(G1),Z(G2); k=H1.shape[0]-1; print(n,'words, %.0f s'%(time.time()-t),flush=True); fixed=list(range(n,k)); sc=H1.diagonal()[:k].clamp(min=1).sqrt()
    def fit(got):
        ix=torch.tensor(got+fixed); A=H1[ix][:,ix]; A=A+torch.diag(5+1e-6*A.diagonal()); b=torch.linalg.solve(A,H1[ix,k]); o=len(got)
        w=H2[n,n]; my=H2[n,k]/w; vy=H2[k,k]/w-my**2; e=(H2[k,k]-2*(b@H2[ix,k])+b@(H2[ix][:,ix]@b))/w; me=my-(b@H2[ix,n])/w; return float(100*(1-(e-me**2)/vy)),b[:o]
    print('every word: %.1f'%fit(list(range(n)))[0],flush=True); got=[]
    while len(got)<36 and time.time()-t<85:
        v,g=max((fit(got+[g])[0],g) for g in range(n) if g not in got); got.append(g)
        if len(got)>6 and len(got)%4==0:
            v2,d=max((fit([x for x in got if x!=d])[0],d) for d in got[:-1])
            if v-v2<0.03: got.remove(d); print('      - %s'%names[d])
        print('%2d + %-26s %.1f'%(len(got),names[g],v),flush=True)
    v,b=fit(got); print('%.1f: '%v+'; '.join('%s %.3f'%(names[g],x) for g,x in zip(got,b.tolist())))
