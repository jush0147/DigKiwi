"""Search for two length-2 messages with no common winning move in a deterministic suffix."""
from cover import *
from generate import cases
import subprocess
from functools import reduce
from operator import or_
from pathlib import Path
from evaluate import solve

labels=[j for j in range(100) if j//10!=j%10]
target=sum(1<<(100*i+j) for i in labels for j in labels if j<i)


def pairs(m):
    united=reduce(or_,m,0)
    if any(mask==united for mask in m):
        return 0
    pairset=0
    for k in bits(united):
        j=k.bit_length()-1
        both=reduce(or_,(s for s in m if s&k),0)
        pairset|=((united^both)&(k-1))<<(100*j)
    return pairset


def masks(obj):
    return [sum(1<<j for j in d) for d in table(obj).values()]


def direct():
    ans={}
    for line in open('target/direct.out'):
        i,*l=line.split()
        s=pairs({(int(h,16)<<60)+int(b,16) for h,b in (e.split(':')for e in l)})
        if s:ans[int(i)]=s
    return ans


def score(case,mode):
    j,w,h,a=case
    z=dict(a,tape=a['tape'][:2]+w[:5],q=''.join(sorted(w[5:])),holes=h)
    r=json.loads(subprocess.check_output(['target/release/second-hole',mode],input=json.dumps(z).encode()))
    d=solve(z,r)
    assert d['n']==1
    return d['data'].get(w[5],{})


def show(t):
    return [divmod(k.bit_length()-1,100) for k in bits(t)]
