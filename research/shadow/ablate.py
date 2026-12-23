import sys, time, numpy as np, torch
sys.path.insert(0,'.'); from err import feats, R
torch.set_num_threads(2)
r=np.concatenate([np.fromfile(f'teach/a{i}.log',R) for i in range(1,6)]); v=np.concatenate([np.fromfile(f'teach/a{i}.log.says','<f4') for i in range(1,6)])
n=len(r); cut=n-60000; x=feats(r,0); y=torch.from_numpy(v-v[:cut].mean())
c=x[:,:60].reshape(-1,6,10); up=torch.arange(1,7).view(1,6,1); h=(c*up).amax(1).long(); tops=torch.nn.functional.one_hot(h,7).float().reshape(n,70)
H=x[:,60:104]; rest=x[:,104:]
sets={'cells, no hole':[x[:,:60],rest],'cells, 1 hole':[x[:,:60],H[:,:11],rest],'cells, 2 holes':[x[:,:60],H[:,:22],rest],'cells, 3 holes':[x[:,:60],H[:,:33],rest],'cells, 4 holes':[x[:,:60],H,rest],
 'holes only':[H,rest],'column heights, 4 holes':[tops,H,rest],'cells and holes, no pieces':[x[:,:60],H]}
pick=sys.argv[2:]
for k,s in sets.items():
    if pick and k not in pick: continue
    z=torch.cat(s,1); torch.manual_seed(0); net=torch.nn.Sequential(torch.nn.Linear(z.shape[1],256),torch.nn.ReLU(),torch.nn.Linear(256,32),torch.nn.ReLU(),torch.nn.Linear(32,1),torch.nn.Flatten(0))
    o=torch.optim.Adam(net.parameters(),lr=3e-3); N=int(sys.argv[1])
    for q in range(N):
        for g in o.param_groups: g['lr']=3e-3*(.01+.99*(1+np.cos(np.pi*q/N))/2)
        i=torch.randint(cut,(2048,)); l=((net(z[i])-y[i])**2).mean(); o.zero_grad(); l.backward(); o.step()
    with torch.no_grad(): e=(y[cut:]-net(z[cut:])).var().item()
    print(f'{k:28s} left {e:.4f}  explained {1-e/y[cut:].var().item():.0%}',flush=True)
