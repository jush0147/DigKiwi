"""Precommitted intervention and pre-reveal predictions. No seed input."""
from model import encode,predict
import numpy as np


def slots():
    return range(12,97,12)


def nominate(log,vote,wide):
    if not vote[0]:
        return None
    keys=next(keys for j,_,_,keys in log if j==vote[1])
    assert keys and keys!=wide
    return [wide,keys]


def evaluate(params,x,dig):
    f=predict(params,np.asarray(x),np.asarray(dig))
    u=f@np.array([1,2,4])
    gain=float(u[1]-u[0])
    return dict(values=f.tolist(),gain=gain,accept=bool(gain>.10))
