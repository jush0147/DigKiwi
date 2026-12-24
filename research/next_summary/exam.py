"""exam.py THREADS NAME..   how much of the exam (four pieces known) a summary explains, read by a small net and linearly.
NAME  cost-D-S or next-D-S: a stored summary, fixed.   svd-D: the summary of #111, from the answers with no piece known.
      answer-D-S: the bottleneck itself trained on the answers, from the stored cost-D-S.   board-S: the whole board, from cost-160-S without its bottleneck."""
import sys, json, copy, numpy as np, torch
from torch import nn
from learn import R, bits, mlp
torch.set_num_threads(int(sys.argv[1])); Q=400; f=('exam.log','more.log')
cap=np.concatenate([np.fromfile(x,R)['cap'][::Q] for x in f]); T=np.concatenate([np.fromfile(x+'.4','<f4').reshape(-1,Q) for x in f]).astype(float); V=np.concatenate([np.fromfile(x+'.says','<f4').reshape(-1,Q) for x in f]).astype(float)
b=np.random.default_rng(1).permutation(Q)[Q//2:]; a=np.setdiff1d(np.arange(Q),b); test=np.arange(1200,1600); rest=np.r_[0:1200,1600:len(cap)]; rest=np.random.default_rng(2).permutation(rest); hold,tr=rest[:1500],rest[1500:]
T=np.minimum(T,np.percentile(T[:1600],99.5)); V=np.minimum(V,np.percentile(V[:1600],99.5)); mu=T[tr].mean(0); Y=(T-mu); sd=Y[tr].std(); y=torch.from_numpy((Y/sd).astype('f4'))
mark=lambda P,i=test:float(1-((Y[i][:,b]-P[:,b])**2).mean()/(Y[i][:,b]**2).mean())
def train(net,x,lr,passes=60,decay=1e-2):  # the pass that does best on the held boards is kept
    o=torch.optim.AdamW(net.parameters(),lr=lr,weight_decay=decay); best=(-9,None); W=256; n=passes*len(tr)//W; g=np.random.default_rng(3)
    for k in range(n):
        for q in o.param_groups: q['lr']=lr*(.01+.99*(1+np.cos(np.pi*k/n))/2)
        i=tr[g.integers(len(tr),size=W)]; l=((net(x[i])-y[i])**2).mean(); o.zero_grad(); l.backward(); o.step()
        if k%200==199 or k==n-1:
            with torch.no_grad(): h=mark(net(x[hold]).numpy()*sd,hold)
            if h>best[0]: best=(h,copy.deepcopy(net.state_dict()))
    net.load_state_dict(best[1])
    with torch.no_grad(): return best[0],mark(net(x[test]).numpy()*sd)
def linear(z):
    F=np.c_[z,(z[:,:,None]*z[:,None,:])[:,*np.triu_indices(z.shape[1])]] if z.shape[1]<=20 else z; F=F-F[tr].mean(0); best=(-9,)
    G,H=F[tr].T@F[tr],F[tr].T@Y[tr]
    for l in (1,10,100,1000,10000):
        w=np.linalg.solve(G+l*np.eye(F.shape[1]),H); h=mark(F[hold]@w,hold)
        if h>best[0]: best=(h,mark(F[test]@w))
    return best
for name in sys.argv[2:]:
    p=name.split('-'); torch.manual_seed(int(p[-1]) if p[0]!='svd' else 0); out=dict(name=name)
    if p[0] in ('answer','board'):
        D=160 if p[0]=='board' else int(p[1]); enc=mlp(60,1024,256,D); enc.load_state_dict(torch.load(f'cost-{D}-{p[-1]}.pt')['enc'])
        net=nn.Sequential(*list(enc)[:-1],nn.Linear(256,1024),nn.ReLU(),nn.Linear(1024,Q)) if p[0]=='board' else nn.Sequential(enc,nn.Linear(D,512),nn.ReLU(),nn.Linear(512,Q)); x=bits(cap); out['held'],out['exam']=max((train(copy.deepcopy(net),x,lr) for lr in (3e-4,1e-3)),key=lambda r:r[0])
    else:
        if p[0]=='svd':
            D=int(p[1]); C=V-V[tr].mean(0); w=np.linalg.eigh(C[tr].T@C[tr])[1][:,::-1][:,:D]; z=np.linalg.solve(w[a].T@w[a]+1e-6*np.eye(D),w[a].T@C[:,a].T).T
        else:
            D=int(p[1]); enc=mlp(60,1024,256,D); enc.load_state_dict(torch.load(name+'.pt')['enc'])
            with torch.no_grad(): z=enc(bits(cap)).numpy().astype(float)
        z=(z-z[tr].mean(0))/(z[tr].std(0)+1e-6); out['linear held'],out['linear exam']=linear(z); x=torch.from_numpy(z.astype('f4'))
        out['held'],out['exam']=max((train(mlp(D,1024,Q),x,lr) for lr in (1e-3,3e-3)),key=lambda r:r[0])
    print(json.dumps({k:round(v,4) if isinstance(v,float) else v for k,v in out.items()}),flush=True)
