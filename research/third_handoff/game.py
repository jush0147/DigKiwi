"""Exact finite scenario tensor. Independently score both stopping horizons."""
from collections import Counter

import json,lzma,csv,sys
import numpy as np
sys.path.insert(0,'../one_spare')
from score import draws,wt,bits

def read(name):
    with lzma.open('../one_spare/evidence/'+name+'.xz','rt') as f:
        yield from map(json.loads,f)

def roots(path='target/rows'):
    tab=csv.DictReader(open('../one_spare/evidence/values.csv'))
    for i,(case,short,long,rec) in enumerate(zip(read('input'),read('paths'),
                                      map(json.loads,open(path)),tab,strict=True)):
        assert short[0]==case[0]==long[0] and short[2]==long[2] and i==int(rec['idx'])
        yield i,case,short[-1],long[-1],rec,long[1]

RANGE=np.arange(1000)
X,Y,Z=RANGE//100,RANGE//10%10,RANGE%10
labels,selection=next((a,b) for q,k,a,b in map(json.loads,
    open('../shared_codes/evidence/ytables')) if q==8 and k=='3')
def word_starts(s,n):
    return np.array([0]+[j for j in range(1,len(s)) if s[j][:n]!=s[j-1][:n]])

def tensor(masks):
    assert len(masks) and len(masks[0])
    b=b''.join((int(w,16) if w else 0).to_bytes(125,'little') for row in masks for w in row)
    return np.unpackbits(np.frombuffer(b,dtype=np.uint8),bitorder='little').reshape(len(masks),-1,1000)

def project(a):
    # Aggregate by group ids a. Values never exceed 2^31.
    order=np.argsort(a,kind='stable')
    pos=np.r_[0,np.nonzero(np.diff(a[order]))[0]+1]
    return lambda t:np.add.reduceat(t[...,order],pos,axis=-1,dtype=np.int32)

def table_groups(tab):
    c=np.zeros(10,int)
    assert sum(tab)==1023 and sum(x.bit_count() for x in tab)==10
    for k,group in enumerate(tab):
        for y in bits(group):c[y]=k
    return X*100+10*c[Y]+Z

class Game:
    def __init__(self,case,short,long):
        tag,h,b,tape,bag,left=case
        self.case=case
        self.g=len(h)
        self.c=int(h[-1])
        self.sel=selection.get(h[-3:],0)
        self.words=draws(bag,self.g-2)
        self.m=len(self.words)
        ws=[word_starts(self.words,n) for n in range(4)]
        self.successor=[np.searchsorted(ws[n+1],ws[n]) for n in range(3)]
        self.w=np.array([wt(x)*wt(y)*wt(z)*(272//(18-wt(x)))*(272//(18-wt(y)))
                         if self.c!=x!=y!=z else 0 for x,y,z in zip(X,Y,Z)],dtype=np.int32)
        self.den=int(self.w.sum())*self.m
        assert self.den==(18-wt(self.c))*272**2*self.m and (self.w>0).sum()==729
        paths={str(hist):row for hist,row in long}
        assert len(paths)==len(long)
        self.ids=[]
        self.hist=[]
        vs,vl=[],[]
        # Keep all short histories even if no extension exists.
        for j,(hist,ms) in enumerate(short):
            assert len(hist) in (self.g,self.g+1)
            self.ids.append(j)
            self.hist.append(hist)
            a=[int(z,16)|int(p,16)|int(q,16) for z,p,q in ms]
            assert self.m%len(a)==0
            vs.append([v for v in a for _ in range(self.m//len(a))])
            vl.append(paths.pop(str(hist),['']*self.m))
        assert not paths
        self.l=tensor(vl)
        sm=np.unpackbits(np.frombuffer(b''.join(w.to_bytes(13,'little') for row in vs
                   for w in row),dtype=np.uint8),bitorder='little').reshape(len(vs),-1,104)[:,:,:100]
        self.s=np.repeat(sm,10,axis=2)
        self.s[:,:,self.w==0]=0
        assert self.s.shape==self.l.shape and np.all(self.l<=self.s)
        self.starts=[]
        for n in (1,2,3):
            a=word_starts(self.hist,n)
            assert len(a)==len({str(row[:n]) for row in self.hist})
            self.starts.append(a)
        self.pred=[np.array([0]),*(np.searchsorted(self.starts[n],self.starts[n-1]) for n in (1,2))]
    def stages(self,t):
        # Each row is an old route. Reduce decisions before summing the preceding reveal.
        out=[None,None,None,None]
        a=np.maximum.reduceat(t,self.starts[2],axis=0)
        for j in (2,1,0):
            out[j+1]=a
            a=np.add.reduceat(a,self.successor[j],axis=1,dtype=np.int32)
            a=np.maximum.reduceat(a,self.pred[j],axis=0)
        out[0]=a[0,0]
        return out
    def late(self,st,groups,cut):
        # Group at root and disclose within-group identity after cut locks.
        # st[cut] is already optimized after the disclosure.
        a=project(groups)(st[cut]*self.w)
        for j in reversed(range(cut)):
            a=np.add.reduceat(a,self.successor[j],axis=1,dtype=np.int32)
            a=np.maximum.reduceat(a,self.pred[j],axis=0)
        return int(a.sum())
    def score(self,groups):
        return int(self.stages(project(groups)(self.l*self.w))[0].sum())
    def lex(self,first,second):
        return self.stages(first.astype(np.int32)*(self.m+1)+second)[0]
