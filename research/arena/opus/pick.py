import torch, sys, time
S=[7,7,18,7,7,128,100,30,16,10,24,40,7,40,11,44,256,512,1344,448,512,512,320,320,256,100,112,175,160,112,180]; O=[sum(S[:i]) for i in range(32)]; N=O[-1]; K=N+129
NAMES='hold,digs x comes,chance to dig,hold digs,digs,cells above holes,heights above holes,covered x over,covered by row,covered columns,gaps,row cells,tallest,cells,steps,holes apart,3x2 anywhere,4x2 anywhere,hold x 3x2,comes x 3x2,3x3 hole0,3x3 hole1,columns by distance 0,columns by distance 1,above both holes,apart x heights,hold x heights,hold x gaps,over x chance,touching holes x hold,row cells x gaps'.split(',')
G1,G2=torch.load('g1.pt'),torch.load('g2.pt'); ONE=N
def solve(ix,L=20.):
    ix=torch.tensor(list(ix)+[ONE]+list(range(N+1,K))); A=G1[ix][:,ix]+L*torch.eye(len(ix),dtype=torch.float64); b=torch.linalg.solve(A,G1[ix,K]); return ix,b
def r2(ix,b,G=G2):
    w=G[ONE,ONE]; my=G[ONE,K]/w; vy=G[K,K]/w-my**2; e=(G[K,K]-2*(b@G[ix,K])+b@(G[ix][:,ix]@b))/w; me=my-(b@G[ix,ONE])/w; return float(100*(1-(e-me**2)/vy))
def ids(gs): return [i for g in gs for i in range(O[g],O[g+1])]
def score(gs): return r2(*solve(ids(gs)))
if __name__=='__main__':
    t=time.time(); print('all %.1f'%score(range(31)))
    for limit,top in ((300,9),(600,8)):
        got=[]
        while len(got)<top:
            v,g=max((score(got+[g]),g) for g in range(31) if g not in got and S[g]<=limit); got.append(g); print('%3.0f s  + %-24s %4d numbers so far: %.1f'%(time.time()-t,NAMES[g],sum(S[i] for i in got),v),flush=True)
        print()
        if time.time()-t>75: break
