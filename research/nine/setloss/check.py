"""Small deterministic tests of the training objective, without game data."""
import numpy as np
from learn import loss, train


def example(prob):
    p=np.zeros((5,16),dtype=float)
    p[:4,0]=-np.log(prob)
    mask=np.array([True,True,True,False])
    b=(np.eye(4),np.zeros(4),np.array([0]),np.zeros(4,dtype=int),
       np.array([0]),np.array([-np.log(.2)]),np.ones(1),mask)
    return b,p


b,p=example([.2,.3,.3,.2])
_,q=example([.2,.1,.5,.2])
for v in (p,q):
    np.testing.assert_allclose(loss(b,v,False),-np.log(.8),atol=1e-12)
    d=loss(b,v)
    assert np.all(d[:3,0]>0) and d[3,0]<0
    np.testing.assert_allclose(d[:,0].sum(),0,atol=1e-12)
single=(*b[:-1],np.array([True,False,False,False]))
np.testing.assert_allclose(loss(single,p),train.objective(single[:-1],p),atol=1e-12)
p[:3,0]+=1000
assert np.isfinite(loss(b,p,False)) and np.isfinite(loss(b,p)).all()
print("Set mass, gradient direction, singleton and extreme-score checks passed")
