import sys, time, numpy as np, torch
sys.path.insert(0,'.'); from err import feats, R
torch.manual_seed(0); torch.set_num_threads(3)
r=np.concatenate([np.fromfile(f'teach/a{i}.log',R) for i in range(1,6)]); v=np.concatenate([np.fromfile(f'teach/a{i}.log.says','<f4') for i in range(1,6)])
n=len(r); cut=n-60000
x=feats(r,0); y=torch.from_numpy(v-v[:cut].mean())
blocks=np.bitwise_count(r['cap']).astype('f4'); A=np.c_[blocks,np.ones(n)]; w=np.linalg.lstsq(A[:cut],v[:cut],rcond=None)[0]
base=v[cut:].var(); print(f'{n} boards, variance of the value {base:.3f}'); print(f'number of blocks alone: left {np.var(v[cut:]-A[cut:]@w):.4f}, a block costs {w[0]:.4f} rows')
X=torch.cat([x,torch.ones(n,1)],1); W=torch.linalg.lstsq(X[:cut].T@X[:cut]+1e-3*torch.eye(119),X[:cut].T@y[:cut]).solution; lin=(y[cut:]-X[cut:]@W).var().item(); print(f'one template (linear): left {lin:.4f}')
class Min(torch.nn.Module):
    def __init__(s,k):
        super().__init__(); s.l=torch.nn.Linear(118,k)
        with torch.no_grad(): s.l.weight.copy_(W[:118]+.05*torch.randn(k,118)); s.l.bias.copy_(W[118]+.1*torch.randn(k)+.05*k**.3)
    def forward(s,x): return s.l(x).min(1).values
def fit(net,secs,lr=3e-3):
    o=torch.optim.Adam(net.parameters(),lr=lr); t0=time.time(); step=0
    while (t:=(time.time()-t0)/secs)<1:
        for g in o.param_groups: g['lr']=lr*(.01+.99*(1+np.cos(np.pi*t))/2)
        i=torch.randint(cut,(2048,)); l=((net(x[i])-y[i])**2).mean(); o.zero_grad(); l.backward(); o.step(); step+=1
    with torch.no_grad(): return (y[cut:]-torch.cat([net(x[i:i+8192]) for i in range(cut,n,8192)])).var().item(), step
S=float(sys.argv[1])
for k in (4,16,64,256,1024):
    net=Min(k); e,s=fit(net,S)
    with torch.no_grad(): u=torch.bincount(torch.cat([net.l(x[i:i+8192]).argmin(1) for i in range(cut,n,8192)]),minlength=k).sort(descending=True).values.numpy(); used=(u.cumsum()<.9*u.sum()).sum()+1
    print(f'best of {k:4d} templates: left {e:.4f} ({1-e/base:.1%} explained), 90% of boards use {used}, {s} steps',flush=True)
for h in (16,64,256):
    net=torch.nn.Sequential(torch.nn.Linear(118,h),torch.nn.ReLU(),torch.nn.Linear(h,1),torch.nn.Flatten(0)); e,s=fit(net,S); print(f'ordinary net of {h:4d}: left {e:.4f}, {s} steps',flush=True)
