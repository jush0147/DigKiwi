"""Finite differences for the joint ranking and remaining-cost training loss."""
import numpy as np
from scipy.sparse import csr_matrix
from train import objective

rng = np.random.default_rng(1729)
p = rng.normal(0,.1,(11,16))
x = csr_matrix(rng.integers(0,3,(7,10)).astype(float))
b = (x,np.array([3,4,4,5,5,6,6]),np.array([0,3]),np.repeat([0,1],[3,4]),
     np.array([1,5]),np.array([4,9]),np.array([.25,.75]))
grad = objective(b,p)
for _ in range(20):
    v = rng.normal(size=p.shape)
    def loss(h):
        return objective(b,p+h*v,False)[0] @ b[-1]
    approx = (loss(1e-6)-loss(-1e-6))/2e-6
    np.testing.assert_allclose(approx,(v*grad).sum(),atol=1e-7,rtol=1e-7)
