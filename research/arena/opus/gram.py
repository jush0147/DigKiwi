"""gram.py FILE OUT BOARDS   Everything that a least-squares fit needs, so that any choice of numbers can be tried at once."""
import sys; sys.path.insert(0,'/home/user/digkiwi-arena/research/arena/opus'); import torch, numpy as np, fit_b as f, time
torch.set_num_threads(2); t=time.time(); Y,X=f.load(sys.argv[1]); n=int(sys.argv[3]); K=6413+129
i=torch.randperm(len(Y),generator=torch.Generator().manual_seed(1))[:n]; Y,X=Y[i],X[i].long(); G=torch.zeros(K+1,K+1)
for y,x in zip(Y.split(6000),X.split(6000)):
    A=torch.zeros(len(y),K+1); A.scatter_add_(1,x,torch.ones_like(x,dtype=torch.float32)); A[:,6413]=1; A[:,K]=y[:,0]-6; A*=y[:,1:].sqrt(); G+=A.T@A
torch.save(G.double(),sys.argv[2]); print('%.0f s'%(time.time()-t))
