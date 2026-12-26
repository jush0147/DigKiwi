"""Test the integer rescue bound on every point of every conditional frontier."""
from collections import Counter,defaultdict
from itertools import groupby
from analysis import load,clock
from front import continuations
from bounds import lower,upper
import sys,json,lzma
from fractions import Fraction as F

def block_sizes(a,N,q,m):
    last=continuations(a['q'],m)
    sizes=[N];pre=q
    for _ in range(m):
        size=len(last[pre])
        assert sizes[-1]%size==0
        sizes.append(sizes[-1]//size)
        pre+=last[pre][0]
    assert sizes[-1]==1
    return sizes

def compute():
    src=open('target/frontier') if '--live' in sys.argv else lzma.open('evidence/frontier.xz')
    frontier=iter(map(json.loads,src))
    count=Counter()
    examples={}
    clocks={}
    same={}
    out=open('target/blocks.csv','w')
    print('root,x,y,q,N,Y,J,L,bound,ceiling,maxgap,loose,naivegap',file=out)
    for i,a,N,res,data,_ in load():
        b=clock(a,'11')
        if b<0:continue
        m=len(a['holes'])-2
        for x,y,q,*pair in data:
            t=pair[b];Y=t[0];J,L=t[-6:-4]
            if res[q]>b or Y==J:continue
            u,v,w,p,n,front=next(frontier)
            assert (u,v,w,p,n)==(i,x,y,q,N)
            blocks=block_sizes(a,N,q,m)
            T=t[:m+2]
            B=lower(T,blocks,Y)
            A=upper(T,blocks,Y)
            assert Y-J<=B<=L
            loose=gap=naivegap=wide=0
            at=0
            for k in range(J+1,Y+1):
                while front[at][1]<k:at+=1
                truth=front[at][0]
                low=lower(T,blocks,k)
                high=upper(T,blocks,k)
                assert k-J<=low<=truth<=high<=N
                wide+=int(high>low)
                gap=max(gap,truth-low)
                naivegap=max(naivegap,truth-(k-J))
                loose+=int(truth>low)
                count.update(targets=1,both=low==high,upper=high==truth,exact=low==truth,naive=truth==k-J)
            count.update(groups=1,all_forced=not wide,end_forced=B==A,end_ceiling=A==L,all_exact=not loose,all_naive=not naivegap,
                         end_exact=L==B,end_naive=L==Y-J,better=B>Y-J,strict=B>Y-J and B<L)
            row=(N,i,x,y,q,t,blocks,front[:6],front[-1])
            key=(tuple(blocks),tuple(t[:m+2]))
            if key in clocks and clocks[key][0]!=L:
                old,prev=clocks[key]
                same[(abs(old-L),-N)]=(row,prev)
            else:clocks[key]=(L,row)
            for k,v in [('maxgap',gap),('gain',B-(Y-J)),('endpoint_gap',L-B),('miss',int(L>B))]:
                if v and (k not in examples or v>examples[k][0] or v==examples[k][0] and N<examples[k][1][0]):
                    examples[k]=(v,row)
            print(i,x,y,q,N,Y,J,L,B,A,gap,loose,naivegap,sep=',',file=out)
    assert next(frontier,None) is None
    print('bound',dict(count))
    print('missed',examples)
    if same:print('same T, different L',max(same),same[max(same)])
if __name__=='__main__':compute()
