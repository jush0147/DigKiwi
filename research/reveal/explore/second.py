from load import *
def table(it):
    R=[]
    for k,o,v,p in it:
        if len(p)<2: continue
        K=kinds(o,v); g=o['garbage_rows']
        for i in range(len(p)):
            for j in range(len(p)):
                if (i==0 or j==0) and K[i]=='dig' and K[j] in('put','clear'):
                    n=min(len(p[i]),len(p[j])); R.append((int(k[0]),g,v[j][3]-v[i][3],(p[i][:n]-p[j][:n]).mean(),K[j]=='put'))
    return np.array(R)
for name,it,N in (('exam of #212',exam212(),3206),('games that go well',lucky(),6456)):
    R=table(it); print(name,len(R),'pairs')
    for put in (1,0):
        for lim in (.1,.3):
            out=[]
            for G in ((3,4,5),(6,),(7,),(8,),(9,)):
                m=(R[:,4]==put)&(abs(R[:,2])<lim)&np.isin(R[:,1],G)
                if m.sum()<8: out.append('%s: n=%d'%(G,m.sum())); continue
                # slope common .85: what is left after the word
                r=R[m,3]+.85*R[m,2]; s=np.unique(R[m,0],return_inverse=True)[1]; n=s.max()+1; w=np.random.default_rng(1).multinomial(n,np.ones(n)/n,8000); q=(w@np.bincount(s,r,n))/(w@np.bincount(s,minlength=n)); out.append('%s: n=%d %+.3f [%+.3f,%+.3f]'%('-'.join(map(str,(G[0],G[-1])[:len(G)])),m.sum(),r.mean(),*np.nanpercentile(q,[2.5,97.5])))
            print(' dig minus','put' if put else 'clear','|word gap| <',lim,'; '.join(out))
