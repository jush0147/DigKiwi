"""Local classification of all 1024 possible one-coordinate cells under two side coordinates."""
from game import *
from menus import solve,maximal
from functools import cache

ALL=(1<<1024)-1
subset=np.array([sum(1<<b for b in range(1024) if b&m==b) for m in range(1024)],dtype=object)
orders=[np.moveaxis(RANGE.reshape(10,10,10),j,-1).reshape(100,10) for j in range(3)]

def masks(g,j,cut=None,st=None):
    # Keep contexts where >=2 values are solvable. Others impose no restriction.
    full=(g.stages(g.l) if st is None else st)[0]
    contexts=orders[j]
    ids=np.flatnonzero(np.count_nonzero(full[contexts],axis=1)>=2)
    result=[ALL]*100
    if not len(ids):return result
    def maximize(v,start,feas):
        opt=np.maximum.reduceat(v,start,axis=0)
        eq=v==np.repeat(opt,np.diff(np.r_[start,len(v)]),axis=0)
        z=np.sum(eq*(1<<np.arange(10,dtype=np.uint16)),axis=-1,dtype=np.uint16)
        ok=subset[z]
        if feas is not None:ok&=feas
        return opt,np.bitwise_or.reduceat(ok,start,axis=0)
    if cut is None:
        opt,feas=maximize(g.l[:,:,contexts[ids]],g.starts[2],None)
        cut=3
    else:
        opt,feas=st[cut][:,:,contexts[ids]],None
    for a in reversed(range(cut)):
        opt=np.add.reduceat(opt,g.successor[a],axis=1,dtype=np.int32)
        if feas is not None:feas=np.bitwise_and.reduceat(feas,g.successor[a],axis=1)
        opt,feas=maximize(opt,g.pred[a],feas)
    assert np.array_equal(opt[0,0],full[contexts[ids]])
    for t,v in zip(ids,feas[0,0]):
        result[int(t)]=int(v)
    return result

@cache
def covers(mask):
    if mask==ALL:return (1023,)
    assert all(mask>>(1<<k)&1 for k in range(10))
    fs=maximal(bits(mask))
    assert sum(1<<b for b in range(1024) if any(b&m==b for m in fs))==mask
    z=solve(fs,1023)
    used=0
    ans=[]
    for v in z:
        ans.append(v&~used)
        used|=v
    assert used==1023 and all(ans)
    return tuple(ans)

def encode(f):
    together=ALL
    for v in f:together&=v
    return together,covers(together),max(len(covers(v)) for v in f)

def main():
    ct=Counter()
    maxk={}
    with open('target/contexts','w') as out:
        for i,case,short,long,rec,calls in roots():
            if not long:continue
            g=Game(case,short,long)
            for j in range(3):
                f=masks(g,j)
                a,c,m=encode(f)
                k=len(c)
                ct[j,k,m]+=1
                if k>1:
                    print(json.dumps([i,j,hex(a),c,m,{n:hex(v) for n,v in enumerate(f) if v!=ALL}],
                         separators=(',',':')),file=out)
                    if j==1:
                        assert all(a>>u&1 for u in c)
                        assert g.score(table_groups(c))==int(g.stages(g.l)[0]@g.w)
                    if k>maxk.get(j,0):
                        print('new high',j,k,i,m,flush=True)
                        maxk[j]=k
    for j in range(3):
        print('coordinate','xyz'[j])
        for k in range(1,11):
            t=[ct[j,k,m] for m in range(1,11)]
            if sum(t):print(k,sum(t),t)
if __name__=='__main__':main()
