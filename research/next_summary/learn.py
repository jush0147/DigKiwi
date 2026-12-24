"""learn.py KIND NUMBERS STEPS SEED THREADS   learn a summary of the board and store it as KIND-NUMBERS-SEED.pt
KIND  cost: tell the cost from the summary.  next: also tell the next summary, four locks on. Both see the same boards."""
import sys, time, json, numpy as np, torch
from torch import nn
R=np.dtype([('cap','<u8'),('d','<f4'),('hand','u1'),('bag','u1'),('holes','<u2')]); C=np.dtype([('act','<u4'),('v','<f4'),('r',R)])
bits=lambda c:torch.from_numpy((c[...,None]>>np.arange(60,dtype='u8')&np.uint64(1)).astype('f4'))
one=lambda x,n:nn.functional.one_hot(torch.from_numpy(np.minimum(x,n-1).astype('i8')),n).float()
question=lambda r:torch.cat([one(r['holes']>>4*k&15,11) for k in range(4)]+[one(r['hand'],7),torch.from_numpy((r['bag'][:,None]>>np.arange(7)&1).astype('f4'))],1)  # 58
def act(a):
    bad=a==0xffffffff; a=np.where(bad,0,a); return torch.cat([one(a&63,60),one(a>>8&3,4),one(a>>16&7,7),torch.from_numpy(bad.astype('f4'))[:,None]],1)  # 72
mlp=lambda *n:nn.Sequential(*[m for a,b in zip(n,n[1:]) for m in (nn.Linear(a,b),nn.ReLU())][:-1])
if __name__=='__main__':
    kind,D,S,seed=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]); torch.manual_seed(seed); torch.set_num_threads(int(sys.argv[5])); torch.set_flush_denormal(True)
    bo=np.fromfile('boards.log',R); v0=np.fromfile('boards.log.says','<f4'); ch=np.fromfile('boards.log.chain',C).reshape(-1,4)
    ex=np.unique(np.concatenate([np.fromfile(f,R)['cap'][::400] for f in ('exam.log','more.log')])); keep=~np.isin(bo['cap'],ex); bo,v0,ch=bo[keep],v0[keep],ch[keep]  # no board of the exam or of the reader
    m,s=np.minimum(v0,12).mean(),np.minimum(v0,12).std(); cut=len(bo)-10000; W=1024
    enc=mlp(60,1024,256,D); head=mlp(D+58,512,128,1); move=mlp(D+72+11,512,512,D); net=nn.ModuleList([enc,head,move]); g=np.random.default_rng(seed)
    val=lambda z,r,v:((head(torch.cat([z,question(r)],1))[:,0]-torch.from_numpy((np.minimum(v,12)-m)/s))**2).mean()
    def losses(i):
        r,c=bo[i],ch[i]; n=len(i); z=enc(bits(r['cap'])); f=c.reshape(-1); zs=enc(bits(f['r']['cap'])); now=(val(z,r,v0[i])+4*val(zs,f['r'],f['v']))/5
        if kind=='cost': return now,now*0,now*0
        zs=zs.view(n,4,D); near=far=0; p=z; old=r
        for k in range(4):
            p=p+move(torch.cat([p,act(c['act'][:,k]),one(old['holes']&15,11)],1)); goal=zs[:,k].detach()
            near=near+((p-goal)**2).mean()/(goal.var(0).mean()+1e-6)/4; far=far+val(p,c['r'][:,k],c['v'][:,k])/4; old=c['r'][:,k]
        return now,near,far
    o=torch.optim.AdamW(net.parameters(),lr=2e-3,weight_decay=1e-4); t0=time.time(); n=0
    while (t:=n/S)<1:
        for q in o.param_groups: q['lr']=2e-3*(.01+.99*(1+np.cos(np.pi*t))/2)
        now,near,far=losses(g.integers(cut,size=W)); l=now+far+.5*near; o.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(),1.); o.step(); n+=1
        if n%500==0: print(kind,D,seed,n,round(time.time()-t0),round(now.item(),3),file=sys.stderr,flush=True)
    with torch.no_grad(): now,near,far=[float(x) for x in losses(np.arange(cut,len(bo)))]
    torch.save(dict(enc=enc.state_dict(),head=head.state_dict(),move=move.state_dict()),f'{kind}-{D}-{seed}.pt')
    print(json.dumps(dict(kind=kind,numbers=D,seed=seed,secs=round(time.time()-t0),steps=n,cost_off=round(now,4),next_off=round(near,4),cost_four_on_off=round(far,4))),flush=True)
