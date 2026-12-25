import sys; import torch, fit_b as f
S=[7,7,18,7,7,128,100,30,16,10,24,40,7,40,11,44,256,1024,1024,1024,896,512,512,330]; names='hold,comes+digs,chance,hold digs,digs,cells above holes,heights above holes,covered x over,covered rows,covered columns,gaps,row cells,tallest,cells,steps,apart,3x2,5x2 hole0,5x2 hole1,5x2 hole2,hold x 3x2,3x3 hole0,3x3 hole1,distance'.split(',')
N=sum(S);K=N+129;tr,te=f.load(sys.argv[1]),f.load(sys.argv[2]); half=slice(0,300000)
Y,X=tr[0][half],tr[1][half]; Yt,Xt=te[0][half],te[1][half]; c=(Y[:,0]*Y[:,1]).sum()/Y[:,1].sum(); w=Y[:,1]
go=lambda b,X:torch.nn.functional.embedding_bag(X,b[:,None],mode='sum')[:,0]
def fit(keep):
    k=torch.ones(K); k[N]=0
    for g in range(24):
        if g not in keep: k[sum(S[:g]):sum(S[:g+1])]=0
    back=lambda r:torch.zeros(K).index_add_(0,X.flatten(),r[:,None].expand(-1,X.shape[1]).flatten())*k
    M=k/(back(w)+20); r=back(w*(Y[:,0]-c)); b=torch.zeros(K); z=M*r; d=z.clone(); rz=r@z
    for _ in range(14):
        q=back(w*go(d,X))+20*d; a=rz/(d@q); b+=a*d; r-=a*q; z=M*r; n=r@z; d=z+n/rz*d; rz=n
    return 100*f.share(Yt[:,0],Yt[:,1],go(b,Xt))
all_=set(range(24)); print('all %.2f'%fit(all_),flush=True)
for g in range(24): print('%-22s %5d numbers: without it %.2f'%(names[g],S[g],fit(all_-{g})),flush=True)
small={g for g in all_ if S[g]<=130}; print('only the small ones, %d numbers: %.2f'%(sum(S[g] for g in small),fit(small)))
