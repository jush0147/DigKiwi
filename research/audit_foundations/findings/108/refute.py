# own code: cluster = seed
import glob,csv,numpy as np
D='WORK/audit/108/research/autopsy/results/'
s=[];h=[];p=[];g=[];h10=[];var=[]
for f in glob.glob(D+'autopsy-*.csv'):
    for r in csv.reader(open(f)):
        if r[1]=='end': continue
        k=[int(x) for x in r[7].split()]; q=[[float(y) for y in x.split(':')] for x in r[8].split()]
        s.append(r[0]);h.append(float(r[2]));p.append(k);g.append([q[i][1] for i in k]);h10.append([q[i][0] for i in k]);var.append(q[k[1]][2])
u,s=np.unique(s,return_inverse=True);h=np.array(h);p=np.array(p);g=np.array(g);var=np.array(var)
R=np.random.default_rng(7).integers(0,128,(10000,128)); C=np.array([np.bincount(r,minlength=128) for r in R])
def r(a,b=None):
    b=np.ones(len(s)) if b is None else b
    A=np.bincount(s,a,128);B=np.bincount(s,b,128);l,u_=np.percentile(C@A/(C@B),[2.5,97.5]);return '%.4f [%.4f, %.4f]'%(A.sum()/B.sum(),l,u_)
ro,di,x4,x16,x64,wb,wd,wm,na,re=[g[:,i] for i in (1,2,4,5,6,8,9,10,11,12)]
print('n',len(s),'roll',r(ro))
print('1 remaining after x16',r(ro-x16))
for n,a in dict(beams=wb,deep=wd,margin=wm,narrow=na,resid=re).items(): print('  ',n,'adds',r(a-x16),'share of rest',r(a-x16,ro-x16),'rest left',r(ro-a))
print('  narrow-beams',r(na-wb),'narrow-deep',r(na-wd))
print('2 dice',r(di,ro),'x64',r(x64,ro),'x4-x64',r(x4-x64),'x4-dice',r(x4-di),'x64-dice',r(x64-di))
lv=p[:,6]!=0
print('  where x64 leaves n',lv.sum(),'x64 gain',r(x64[lv].sum()/lv.sum()*np.ones(len(s)))[:6],'dice left',(p[lv,2]!=0).mean(),'dice left where x64 stays',(p[~lv,2]!=0).mean())
print('3 roll-dice',r(ro-di),'roll-x16',r(ro-x16),'same first lock x16/roll',(p[:,5]==p[:,1]).mean())
for n,m in dict(all=lv|True,leave=lv,stay=~lv).items():
    a=ro[m];e=var[m]/64;print('4',n,m.sum(),'hoped %.3f real %.3f >=.3 %.3f <=0 %.3f noise se %.3f sd true %.3f'%(h[m].mean(),a.mean(),(a>=.3).mean(),(a<=0).mean(),e.mean()**.5,max(a.var()-e.mean(),0)**.5), 'gain',r(ro*m,m*1.))
