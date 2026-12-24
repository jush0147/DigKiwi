"""fit.py KIND NUMBERS SECONDS SEED   learn a summary of the board, keep its reading of the exam and reading boards
KIND  cost: tell the cost from the summary.  next: also tell the next summary, four locks on.
      answer: straight from the exam's kind of answers, the best this bottleneck can do.  board: the same without a bottleneck.
Then train a reader on read.log with the summary fixed, and sit the exam."""
import sys, time, json, numpy as np, torch
from torch import nn
kind,D,S,seed=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]); torch.manual_seed(seed); torch.set_num_threads(int(sys.argv[5]) if len(sys.argv)>5 else 2)
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')]); C=np.dtype([('act','<u4'),('v','<f4'),('r',R)])
bits=lambda c:torch.from_numpy((c[...,None]>>np.arange(60,dtype='u8')&np.uint64(1)).astype('f4'))
one=lambda x,n:nn.functional.one_hot(torch.from_numpy(np.minimum(x,n-1).astype('i8')),n).float()
def ask0(r): return torch.cat([one(r['holes']>>4*k&15,11) for k in range(4)]+[one(r['hand'],7),torch.from_numpy((r['bag'][:,None]>>np.arange(7)&1).astype('f4'))],1)  # 58
def ask4(r,b): return torch.cat([ask0(r)]+[one(b[:,k],7) for k in range(4)]+[one(b[:,k],10) for k in range(4,13)],1)  # 176
def act(a):
    bad=a==0xffffffff; a=np.where(bad,0,a); return torch.cat([one(a&63,60),one(a>>8&3,4),one(a>>16&7,7),(torch.from_numpy(bad.astype('f4')))[:,None]],1)  # 72
mlp=lambda *n:nn.Sequential(*[m for a,b in zip(n,n[1:]) for m in (nn.Linear(a,b),nn.ReLU())][:-1])
cap20=lambda v:np.minimum(v,12.).astype('f4')  # hopeless boards are clipped, as closed.py clips the top half percent
def loop(params,secs,step,lr=2e-3):
    o=torch.optim.AdamW(params,lr=lr,weight_decay=1e-4); t0=time.time(); n=0; run=0
    while (t:=(time.time()-t0)/secs)<1:
        for g in o.param_groups: g['lr']=lr*(.01+.99*(1+np.cos(np.pi*t))/2)
        l=step(); o.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(params,1.); o.step(); n+=1; run=l.item() if n==1 else .99*run+.01*l.item()
    return n,run
read=np.fromfile('read.log',R); A=np.fromfile('read.log.4','<f4'); K=np.fromfile('read.log.bring','u1').reshape(-1,13); read,A,K=read[400:],A[400:],K[400:]
B,Q=1600,400; exam=np.fromfile('exam.log',R); T=np.fromfile('exam.log.4','<f4').reshape(B,Q).astype(float); top=np.percentile(T,99.5); T=np.minimum(T,top); EK=np.fromfile('exam.log.bring','u1').reshape(-1,13)[:Q]
A=np.minimum(A,top).astype('f4'); mean,sd=A.mean(),A.std(); y=torch.from_numpy((A-mean)/sd); n=len(read); hold=min(20000,n//4)
enc=mlp(60,1024,256,D) if kind!='board' else nn.Identity(); info={}
if kind in ('cost','next'):
    bo=np.fromfile('boards.log',R); v0=np.fromfile('boards.log.says','<f4'); ch=np.fromfile('boards.log.chain',C).reshape(-1,4); m,s=np.minimum(v0,12).mean(),np.minimum(v0,12).std()
    head=mlp(D+58,512,128,1); move=mlp(D+72+11,512,512,D); net=nn.ModuleList([enc,head,move]); W=2048
    val=lambda z,r,v:((head(torch.cat([z,ask0(r)],1))[:,0]-torch.from_numpy((np.minimum(v,12)-m)/s))**2).mean()
    def step():
        i=np.random.default_rng(int(torch.randint(1<<40,(1,)))).integers(len(bo),size=W); r=bo[i]; c=ch[i]; z=enc(bits(r['cap'])); l=val(z,r,v0[i])
        if kind=='cost':  # sees the later boards too, so that both kinds learn from the same boards
            k=c.reshape(-1); return (l+4*val(enc(bits(k['r']['cap'])),k['r'],k['v']))/5
        near=0; zs=enc(bits(c['r']['cap'].reshape(-1))).view(W,4,D); l=(l+4*val(zs.reshape(-1,D),c['r'].reshape(-1),c['v'].reshape(-1)))/5; far=0; p=z; old=r
        for k in range(4):
            p=p+move(torch.cat([p,act(c['act'][:,k]),one(old['holes']&15,11)],1)); goal=zs[:,k].detach(); near=near+((p-goal)**2).mean()/(goal.var(0).mean()+1e-6)/4; far=far+val(p,c['r'][:,k],c['v'][:,k])/4; old=c['r'][:,k]
        info['next off']=near.item(); info['cost four on']=far.item(); return l+far+.5*near
    np.random.seed(seed); info['steps'],info['loss']=loop(list(net.parameters()),S,step)
reader=mlp((60 if kind=='board' else D)+176,1024,512,256,1); size=4096
if kind in ('cost','next'):
    with torch.no_grad(): u,inv=np.unique(read['cap'],return_inverse=True); Z=torch.cat([enc(bits(u[i:i+8192])) for i in range(0,len(u),8192)]); zm,zs_=Z.mean(0),Z.std(0)+1e-6; Z=(Z-zm)/zs_; inv=torch.from_numpy(inv)
    see=lambda i:Z[inv[i]]; put=lambda c:(enc(bits(c))-zm)/zs_
else: see=lambda i:enc(bits(read['cap'][i.numpy()])); put=lambda c:enc(bits(c))
X=lambda i,z:torch.cat([z,ask4(read[i.numpy()],K[i.numpy()])],1)
def step2():
    i=torch.randint(hold,n,(size,)); return ((reader(X(i,see(i)))[:,0]-y[i])**2).mean()
info['reader steps'],info['reader loss']=loop(list(reader.parameters())+(list(enc.parameters()) if kind=='answer' else []),S,step2)
with torch.no_grad():
    i=torch.arange(hold); e=torch.cat([reader(X(j,see(j)))[:,0]-y[j] for j in i.split(4096)]); info['held out pairs']=1-e.var().item()/y[:hold].var().item()
    cut=1200; b=np.random.default_rng(1).permutation(Q)[Q//2:]  # the held out questions of closed.py
    qs=ask4(exam[:Q][b],EK[b]); z=put(exam['cap'][::Q]); P=torch.cat([reader(torch.cat([z[k].expand(len(b),-1),qs],1))[:,0][None] for k in range(cut-400,B)]).numpy()*sd+mean  # 400 boards for the means, 400 for the marks
mu=T[:cut].mean(0); t=(T-mu)[cut:][:,b]; pm=P[:400].mean(0); base=(t**2).mean()
info['exam']=1-((t-(P-pm)[400:])**2).mean()/base; info['exam as is']=1-((t-(P-mu[b])[400:])**2).mean()/base
Zs=((z-z.mean(0))/(z.std(0)+1e-6)).numpy(); best=None  # the linear reading of closed.py, which learns from 1,200 boards of the exam itself
F=np.c_[Zs,(Zs[:,:,None]*Zs[:,None,:])[:,*np.triu_indices(Zs.shape[1])]] if Zs.shape[1]<=20 else Zs; F=F-F[:cut].mean(0); Y=(T-mu)[:,b]
fit=lambda q,l:np.linalg.solve(F[:q].T@F[:q]+l*np.eye(F.shape[1]),F[:q].T@Y[:q])
l=min((1,10,100,1000),key=lambda l:((Y[960:cut]-F[960:cut]@fit(960,l))**2).mean()); info['exam linear']=1-((Y[cut:]-F[cut:]@fit(cut,l))**2).mean()/base
print(json.dumps(dict(kind=kind,numbers=D,seed=seed,secs=S,**{k:round(float(v),4) for k,v in info.items()})),flush=True)
