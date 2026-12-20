"""Finite session control. Inputs are time left, unused starts and public counters.
Hard proofs are external. Every probabilistic exit must be labelled separately.
"""
from functools import lru_cache
import numpy as np

LAWS=('thin','five','six')
NEON={100:(10,21,31,42,53,64,76,88),90:(9,19,29,39,49,59,69,79)}
PPS=3.7


def law(size,kind):
    if size==6:
        # Preserve total mass, mean and second moment exactly across the laws.
        x,y={'thin':(0.,0.),'five':(.03,0.),'six':(0.,.01)}[kind]
        return np.array([0.,0.,.0394-x-3*y,.7086+3*x+8*y,.2520-3*x-6*y,x,y])
    # Match the per-lock moments on a terminal seven or nine piece block.
    p=law(6,'thin')
    k=np.arange(len(p))
    mu=p@k
    var=p@((k-mu)**2)
    j=round(mu*size/6)
    z=mu*size/6-j
    b=var*size/6+z*z
    q=np.zeros(size+1)
    q[j-1:j+2]=[(b-z)/2,1-b,(b+z)/2]
    assert min(q)>=0
    return q


def blocks(target):
    assert target in (159,175)
    return [6]*(target//6-1)+[6+target%6]


def steps(seconds):
    return int(np.floor(PPS*seconds+1e-8))


class Table:
    """One-model reach probability on a nominal clock, no future observations."""
    def __init__(self,target,goal,seconds,cap,setup,kind):
        self.target=target
        self.goal=goal
        self.limit=steps(seconds)
        self.fee=int(np.ceil(PPS*setup-1e-8))
        self.bits={}
        W=self.limit+1
        remaining=np.arange(W)
        V=np.zeros(W)
        self.values=[]
        for j in range(cap):
            # V[r] is the value of the j unused starts at time r.
            a=np.broadcast_to(V,(goal+1,W)).copy()
            a[goal]=1
            t=target
            for n in reversed(blocks(target)):
                t-=n
                c=np.zeros_like(a)
                for k,p in enumerate(law(n,kind)):
                    if p:
                        c[:goal+1-k,n:]+=p*a[k:,:W-n]
                        c[goal+1-k:,n:]+=p
                # Let the clock expire if this block cannot be completed.
                # Never trade the last attempt or spend a start on a tie.
                if j and t:
                    room=(remaining>=self.fee+target)&(remaining<target-t+j*(self.fee+target))
                    stop=room[None,:]&(V>c*(1+1e-12))
                    c=np.where(stop,V,c)
                    self.bits[j,t]=np.packbits(stop,axis=1,bitorder='little')
                c[goal]=1
                a=c
            assert t==0
            launch=np.zeros(W)
            launch[self.fee:]=a[0,:W-self.fee]
            assert np.all(launch>=V-1e-12)
            V=launch
            self.values.append(float(V[-1]))

    def stop(self,t,d,left,unused):
        b=self.bits.get((unused,t))
        if b is None or d>=self.goal:
            return False
        r=steps(left)
        assert 0<=r<=self.limit
        return bool(int(b[d,r//8]) & (1<<(r%8)))


@lru_cache(maxsize=12)
def tables(target,goal,seconds,cap,setup):
    return tuple(Table(target,goal,seconds,cap,setup,kind) for kind in LAWS)


def reserve(tables,t,d,left,unused):
    return all(a.stop(t,d,left,unused) for a in tables)


def renewal(t,d,thresholds):
    return t in range(18,145,18) and d<thresholds[t//18-1]
