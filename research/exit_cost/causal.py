"""Conditional value before each chosen placement, after placement, after reveal."""
import subprocess, sys
from pathlib import Path
from public import games, forms, encode
from frontier import requests
from measure import table
from fractions import Fraction

def study(binary,folder,limit):
    all_queries={}
    index={}
    for i,a,t,j,k,g in games():
        if a!='branch':continue
        for key,args in requests(i,t,j,k,g,limit):
            _,_,s,mode,hd=key
            if hd or mode=='realized':continue
            index[i,s,mode]=args[:-1]
            all_queries[args[:-1]]=None
    print(len(all_queries),flush=True)
    lines=subprocess.check_output([binary],input=encode([*forms(),*all_queries]),text=True).splitlines()
    solved=dict(zip(all_queries,[list(map(int,x.split())) for x in lines],strict=True))
    print([sum(vals) for vals in zip(*solved.values())],flush=True)
    rows=[]
    def at(i,t,mode='public'):
        return solved[index[i,t,mode]]
    for i,t,mode in index:
        if mode!='placed':continue
        start,after,end=[at(i,t-1),at(i,t,'placed'),at(i,t)]
        a,b,c=[Fraction(*r[:2]) for r in (start,after,end)]
        assert 0<=b<=a<=1 and 0<=c<=1, (i,t,a,b,c)
        assert start[1]==after[1] and after[1]%end[1]==0
        assert end[0]<=after[0] and end[1]-end[0]<=after[1]-after[0]
        rows.append(dict(i=i,step=t,n=start[1],before=start[0],placed=after[0],n_after=end[1],revealed=end[0],
                         action_loss=str(a-b),reveal_change=str(c-b)))
    table(folder/f'causal{limit}.csv',rows)
if __name__=='__main__':study(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]))
