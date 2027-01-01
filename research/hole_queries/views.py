"""Read the frozen paths. A support mask uses bit 10*x + y for columns x,y."""
import json
import lzma
from collections import defaultdict
from functools import reduce
from operator import or_
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / 'sixth_preview' / 'evidence'

def source(name):
    with lzma.open(SRC / (name+'.xz'), 'rt') as f:
        yield from map(json.loads, f)

def bits(x):
    while x:
        y = x & -x
        yield y.bit_length()-1
        x -= y

def union(masks):
    return reduce(or_, masks, 0)

def maximal(masks):
    keep = []
    for m in sorted(set(masks), key=lambda x:(-x.bit_count(),x)):
        if m and all(m & old != m for old in keep):
            keep.append(m)
    return tuple(keep)

def groups(table='routes'):
    profiles = {(p['a'],p['k']):p for p in source('profiles')}
    for a,k,us,roots,cost in source(table):
        p = profiles[a,k] if table!='cases' else None
        g = p['g'] if p else 3
        assert cost['upper']==0
        for z,(_,_,_,routes) in enumerate(roots):
            support = [defaultdict(int) for u in us]
            for route,at,entries in routes:
                path = tuple((piece,*b) for piece,b in route[:g+int(at<g)])
                for xy,mask in entries:
                    assert xy//10!=xy%10
                    for i in bits(mask):
                        support[i][path] |= 1<<xy
            for u,d in zip(us,support):
                if d:
                    yield (a,k,z,u),g,dict(d)

def trie(d):
    t={}
    for path,v in d.items():
        node=t
        for action in path[:-1]:
            node=node.setdefault(action,{})
        assert path[-1] not in node
        node[path[-1]]=v
    return t
