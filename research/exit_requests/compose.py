"""Reusable interface. evaluate(program, X) takes nonnegative scores [exit, word, 81]."""
import json,lzma
import numpy as np

def read_position(i,path='evidence/programs.xz'):
    with lzma.open(path,'rt') as f:
        for j,s in enumerate(f):
            if j==i:return json.loads(s)
    raise IndexError(i)

def evaluate(program,X):
    """Return the maximum *sum*. Include scenario weights in X. Zero gives a zero outside option."""
    X=np.asarray(X)
    if X.ndim!=3 or X.shape[2]!=81 or np.any(X<0):
        raise ValueError('expected nonnegative [exit,word,81]')
    if program is None:return 0
    def reduce(a,w,h):
        if a.shape==(w,h):return a
        return a.reshape(w,a.shape[0]//w,h,a.shape[1]//h).sum(axis=(1,3))
    def visit(node):
        if isinstance(node,int):return X[node]
        w,h,options=node
        best=None
        for action in options:
            value=reduce(visit(action),w,h)
            best=value if best is None else np.maximum(best,value)
        return best
    return visit(program).sum().item()

if __name__=='__main__':
    ids,words,holes,exits,program=read_position(437)
    print(ids,len(words),len(holes),len(exits))
    for req in [[('10',768),('01',804)],[('10',768),('01',891)]]:
        X=np.zeros((len(exits),len(words),81),np.int64)
        for xy,e in req:X[e,words.index('L'),holes.index(xy)]=1
        print(req,evaluate(program,X))
