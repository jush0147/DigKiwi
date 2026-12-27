"""lesson.py DIR fake|ENDS.gz..   Teach V2 Wide's net what it misprices where its plans end, and grade the lesson on walks it never saw.
DIR holds main.csv (measured costs), words.tsv, ends-boards.tsv (`headroom_ends NET 56 0 4`) and dense.bin, the dense net as shipped.
Label of an end: V2 Wide playing on there less the net's price, against the other locks of the same board in the same future. `fake` makes labels up."""
import sys,os,struct,gzip,time,numpy as np,torch
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import words as w
S=sys.argv[1].rstrip('/')+'/'; torch.set_num_threads(4)
def net(path):
    v=open(path,'rb').read(); assert v[:4]==b'DENS'; n=struct.unpack('<I',v[4:8])[0]; z=struct.unpack(f'<{n+1}I',v[8:12+4*n]); x=np.frombuffer(v[12+4*n:],'<f4'); L=[]; p=0
    for a,b in zip(z,z[1:]): L.append((torch.tensor(x[p:p+a*b].reshape(a,b).copy()),torch.tensor(x[p+a*b:p+a*b+b].copy()))); p+=a*b+b
    assert p==len(x); return L
def forward(L,x):
    """Value and the last hidden layer."""
    h=(x@L[0][0]+L[0][1]).clamp(0,1); H=[h]
    for i,(W,b) in enumerate(L[1:-1]):
        y=h.clamp(min=0)@W+b; h=y+h if i>0 and W.shape[0]==W.shape[1] else y; H.append(h)
    # as in dense.rs: a layer past the first that keeps its width adds to it
    return (h.clamp(min=0)@L[-1][0]+L[-1][1]).squeeze(-1),H
def bits(cap,hand,bag,holes):
    """n x 118 inputs of the dense net."""
    n=len(cap); x=np.zeros((n,118),np.float32); c=cap[:,None]>>np.arange(60)&1; x[:,:60]=c
    for i in range(4): x[np.arange(n),60+11*i+holes[:,i]]=1
    x[np.arange(n),104+hand]=1; x[:,111:]=bag[:,None]>>np.arange(7)&1; return x
def boards():
    """key -> for every lock an array of worlds x (cap, hand, digs, bag, h0..h3), or None where a plan is missing"""
    E={}
    for l in open(S+'ends-boards.tsv'):
        s,t,*r=l.rstrip('\n').split('\t'); q=[]
        for x in r:
            v=[]
            for y in x.split(';'):
                if y=='-': v.append([-1]*8); continue
                a,b,c,d,h=y.split(','); v.append([int(a),int(b),int(c),int(d)]+[int(z) for z in h[:4]])
            q.append(v)
        E[s,int(t)]=np.array(q,np.int64)
    return E
def labels(paths,E):
    Y={}
    for p in paths:
        for l in gzip.open(p,'rt'):
            s,t,*r=l.rstrip('\n').split('\t'); Y[s,int(t)]=np.array([[[np.nan]*3 if y=='-' else [float(z) for z in y.split(',')] for y in x.split(';')] for x in r])/1000
    return Y
E=boards(); B=w.measured(S+'main.csv'); W=w.words([S+'words.tsv']); L=net(S+'dense.bin'); r=np.random.default_rng(0)
fake=sys.argv[2]=='fake'
if fake:
    Y={}
    for k,a in E.items():
        c=a[...,0]; low=sum((c>>i&1) for i in range(10)); up=sum((c>>i&1) for i in range(10,60)); true=.06*np.maximum(0,up-6)-.05*(low>=7)+.04*(a[...,1]==2); common=r.normal(0,.6,(1,a.shape[1])); Y[k]=np.stack([np.zeros(c.shape),true+common+r.normal(0,.45,c.shape),true+common+r.normal(0,.5,c.shape)],-1)
else: Y=labels(sys.argv[2:],E)
keys=[k for k in E if k in Y]; print(len(keys),'boards'); T0=time.time()
rows=[];X=[];lab=[];grp=[];wt=[];wk=[];n=0; at={}
for b,k in enumerate(keys):
    a=E[k]; K,F,_=a.shape; ok=(a[...,0]>=0)&np.isfinite(Y[k][...,0]); ok&=ok.all(0); said=np.array(B[k][0]); f=a.reshape(-1,8).copy(); f[f[:,0]<0]=0
    X.append(bits(f[:,0],f[:,1],f[:,3],f[:,4:]).astype(np.uint8)); y=(Y[k][...,2]-Y[k][...,0]); y2=(Y[k][...,1]-Y[k][...,0]); lab.append(np.stack([np.where(ok,y,0),np.where(ok,y2,0)],-1).reshape(-1,2))
    wt.append((ok*np.exp(-said/.3)[:,None]).reshape(-1)); grp.append((np.arange(F)[None]+n).repeat(K,0).reshape(-1)); n+=F; wk+= [k[0]]*(K*F); at[k]=(b,K,F)
X=torch.tensor(np.concatenate(X)); lab=torch.tensor(np.concatenate(lab),dtype=torch.float32); wt=torch.tensor(np.concatenate(wt),dtype=torch.float32); grp=torch.tensor(np.concatenate(grp)); wk=np.array(wk)
size=[at[k][1]*at[k][2] for k in keys]; start=np.r_[0,np.cumsum(size)]
with torch.no_grad(): out=[forward(L,x.float()) for x in X.split(20000)]; V=torch.cat([o[0] for o in out]); H=torch.cat([o[1][-1] for o in out]); H3=torch.cat([o[1][-2] for o in out])
print('ends',len(X),'features',H.shape,H3.shape,f'{time.time()-T0:.0f} s')
def center(z,g,q,n):
    """Less the weighted mean of its group (one board in one world)."""
    s=torch.zeros(n,z.shape[1]).index_add_(0,g,z*q[:,None]); m=torch.zeros(n).index_add_(0,g,q).clamp(min=1e-9); return z-(s/m[:,None])[g]
u=np.array(sorted(set(wk))); fold={x:i%5 for i,x in enumerate(r.permutation(u))}; f=np.array([fold[x] for x in wk])
def ridge(Z,y,lam):
    g=torch.zeros(len(Z)); C=center(Z,grp,wt,n); D=center(y[:,None],grp,wt,n)[:,0]
    for q in range(5):
        m=torch.tensor(f!=q); a=C[m]; A=(a*wt[m][:,None]).T@a; A+=lam*torch.eye(A.shape[0]); b=torch.linalg.solve(A,(a*wt[m][:,None]).T@D[m]); t=torch.tensor(f==q); g[t]=Z[t]@b
    return g
def mlp(y,hidden,lr,epochs,wd,Z=None):
    g=torch.zeros(len(X)); inp=X if Z is None else Z
    for q in range(5):
        torch.manual_seed(q); d=inp.shape[1]; net_=torch.nn.Sequential(torch.nn.Linear(d,hidden),torch.nn.ReLU(),torch.nn.Linear(hidden,32),torch.nn.ReLU(),torch.nn.Linear(32,1)); opt=torch.optim.AdamW(net_.parameters(),lr=lr,weight_decay=wd)
        tb=[i for i,k in enumerate(keys) if fold[k[0]]!=q]; steps=epochs*len(tb)//32; sch=torch.optim.lr_scheduler.OneCycleLR(opt,lr,total_steps=steps+1)
        s=0
        for e in range(epochs):
            p=np.random.default_rng(100*q+e).permutation(tb)
            for i in range(0,len(p)-31,32):
                ix=torch.cat([torch.arange(start[j],start[j+1]) for j in p[i:i+32]]); gg=grp[ix]; _,gg=torch.unique(gg,return_inverse=True); m=int(gg.max())+1; o=net_(inp[ix].float()); c=center(o-y[ix][:,None],gg,wt[ix],m)[:,0]; loss=(wt[ix]*c*c).sum()/wt[ix].sum(); opt.zero_grad(); loss.backward(); opt.step(); sch.step()
        with torch.no_grad(): t=torch.tensor(f==q); g[t]=torch.cat([net_(z.float())[:,0] for z in inp[t].split(20000)])
    return g
def fit(g,y):
    """Share of the learnable: weighted slope and correlation of centred labels with the centred guess."""
    a=center(g[:,None],grp,wt,n)[:,0]; b=center(y[:,None],grp,wt,n)[:,0]; q=wt; s=(q*a*b).sum()/(q*a*a).sum(); return float(s),float((q*a*b).sum()/((q*a*a).sum()*(q*b*b).sum())**.5),float(((q*a*a).sum()/q.sum())**.5)
allk=list(B); atw,kk,R=w.weigh([b[0] for b in allk]); inn=np.array([k in at or len(B[k][0])<2 for k in allk]); one=inn.astype(float); pos={k:i for i,k in enumerate(allk)}
def grade(name,g,lam=1.):
    v=np.zeros(len(allk)); ch=v.copy(); v2=v.copy()
    for k in keys:
        b,K,F=at[k]; z=g[start[b]:start[b+1]].reshape(K,F).numpy(); ok=wt[start[b]:start[b+1]].reshape(K,F).numpy()[0]>0; e=lam*(z[:,ok].mean(1) if ok.any() else np.zeros(K)); c=B[k][1]; gain=[(c[0][:len(x)]-x).mean() for x in c]
        j=int(np.argmin(W[k]['a384']+e)); v[pos[k]]=gain[j]; ch[pos[k]]=j>0; own=np.where(np.isfinite(W[k]['v32']),W[k]['v32'],9); j=int(np.argmin(own+e)); v2[pos[k]]=gain[j]
    a=np.array(w.ratio(v,one,atw,kk,R))*100/w.PACE; b=np.array(w.ratio(v2,one,atw,kk,R))*100/w.PACE; print(f'{name:34} on a384 {a[0]:+.2f} [{a[1]:+.2f}, {a[2]:+.2f}]   on v32 {b[0]:+.2f} [{b[1]:+.2f}, {b[2]:+.2f}]  other lock {100*ch.sum()/inn.sum():.1f}%  {time.time()-T0:.0f} s',flush=True)
grade('nothing learned',torch.zeros(len(X)))
if fake: print('(grades of made-up labels mean nothing; the fit is the check)')
for nm,y in (('played',lab[:,0]),('looked',lab[:,1])):
    G={'ridge 300':ridge(torch.cat([X.float(),H],1),y,300),'ridge 3000':ridge(torch.cat([X.float(),H],1),y,3000),'small net':mlp(y,64,2e-3,3,.01),'larger net':mlp(y,256,2e-3,6,.1),'on net layers':mlp(y,64,2e-3,3,.01,torch.cat([X.float(),H,H3],1))}
    G={('MAIN: ' if nm=='played' else '')+'mean of three':(G['ridge 3000']+G['small net']+G['on net layers'])/3,**G}
    for k_,g in G.items(): print(nm,k_,'slope %.2f corr %.3f size %.3f'%fit(g,y)); grade(f'{nm} {k_}',g)
