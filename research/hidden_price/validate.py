"""Replay the registered trajectories, the alternative forks and every
winning scenario. The second simulator uses its own movement implementation."""
from game_data import games
from pathlib import Path
from collections import Counter
import sys,json
sys.path.insert(0,'../o_choice')
from witness import advance,holes,TYPES
from proof import shape
sys.path.insert(0,'../late_branch')
from second_check import replay

def words(o):
    q=o['current']+''.join(o['next'])
    tail=q[-(o['locked']%7):]if o['locked']%7 else ''
    assert len(set(tail))==len(tail)
    w=['']
    for _ in range(o['garbage_rows']-3):
        w=[v+p for v in w for p in TYPES if p not in (tail+v)[len(tail+v)//7*7:]]
    return w
def weight(x):
    return 1 if x in (0,9)else 2

def label(o,a,w):
    j=a['locked']-o['locked']
    k=o['garbage_rows']-(o['remaining']-a['remaining'])
    z=holes(a)[k] if k<a['garbage_rows']else '?'
    return f'{j}/{w[:j]}/{z}'

def checkmove(a,b,k,m):
    p,r,x,y=m>>12,(m>>9)&3,(m>>5)&15,(m&31)-1
    assert TYPES[p]==(a['hold']if k[0]=='Hold'else a['current'])
    g=a['garbage_rows']
    cap=a['rows'][g:]
    for j,mask in enumerate(shape[p,r,x]):
        if y+j==-1:assert mask^1023==a['rows'][g-1]
        else:
            assert not cap[y+j]&mask
            cap[y+j]|=mask
    assert a['remaining']-b['remaining']==int(y==-1)
    target=b['rows'][b['garbage_rows']:]
    want=[v for v in cap if v!=1023]
    while want and not want[-1]:want.pop()
    while target and not target[-1]:target.pop()
    assert want==target

def scripts(o,policy,values,tot):
    bag=words(o)
    g=o['garbage_rows']
    keys=policy['program']
    visited=set()
    scenarios=set()
    e=l=0
    for i,path in policy['worlds']:
        w,R=bag[i//10],i%10
        assert i not in scenarios
        scenarios.add(i)
        assert R!=holes(o)[g-1]
        assert g+1<=len(path)<=g+3
        l+=weight(R)
        if len(path)<=g+2:e+=weight(R)
        # No later observation is admitted to the policy. Exercise two
        # different legal completions of the irrelevant lower hole sequence.
        for stride in (1,7):
            h=holes(o)[:g]+[R]
            while len(h)<o['remaining']:h.append((h[-1]+stride)%10)
            src=o['current']+''.join(o['next'])+w
            while len(src)<len(path)+6:
                n=(o['locked']+1+len(src))%7
                rest=set(TYPES)-set(src[-n:]if n else '')
                src+=''.join(sorted(rest,reverse=stride==7))
            a=o
            for j,m in enumerate(path):
                tag=label(o,a,w)
                k=keys[tag]
                visited.add(tag)
                b=advance(a,k,src[j:],h[o['remaining']-a['remaining']:])
                checkmove(a,b,k,m)
                assert o['remaining']-b['remaining']<=g or j==len(path)-1
                a=b
                tot['replayedScriptLocks']+=1
            assert o['remaining']-a['remaining']==g+1
        tot['winningBranches']+=1
    assert visited==set(keys)and values==[e,l]
    tot['programEntries']+=len(keys)
    return scenarios

def verify(folder=Path('blind'),ids=None):
    tot=Counter()
    for i,tr,end,rows,t in games(folder,ids):
        tot['starts']+=1
        old=[(r['observation'],r['decision']['inputs'])for r in tr if r['decision']['action']=='play']
        q,h={},{}
        tot['baselineLocks']+=replay(old,100-end['cleared'],q,h)
        for r in rows:
            o=old[r['t']][0]
            assert r['unit']==(18-weight(holes(o)[o['garbage_rows']-1]))*len(words(o))
        if t is None:continue
        o=old[t][0]
        r=next(r for r in rows if r['t']==t)
        g=r['g']
        for p,v in zip(r['policies'],[r['pairs'][0],r['pairs'][-1]],strict=True):
            wins=scripts(o,p,v,tot)
            fork=p['fork']
            tr2=fork['trace']
            assert fork['pieces']==t+len(tr2)
            tot['forkLocks']+=replay(old[:t]+tr2,fork['remaining'],q,h)-t
            assert tr2[0][0]==o
            n=0
            w=''
            for j,(a,keys)in enumerate(tr2):
                if o['remaining']-a['remaining']>g or j==g+3:break
                if j and j<=g-3:w+=a['next'][-1]
                tag=label(o,a,w)
                if tag not in p['program']:break
                assert p['program'][tag]==keys
                n+=1
            assert n==fork['script']
            full=''.join(q[t+7+j]for j in range(g-3))
            R=(1023^h[100-o['remaining']+g]).bit_length()-1
            idx=words(o).index(full)*10+R
            if idx in wins:
                assert n==len(dict(p['worlds'])[idx])
                assert o['remaining']-(tr2[n][0]['remaining']if len(tr2)>n else fork['remaining'])==g+1
            tot['arms']+=1
        assert all(h[j]!=h[j-1]for j in range(1,len(h)))
        assert all(len(set(q[j]for j in range(k,min(k+7,len(q)))))==min(7,len(q)-k) for k in range(0,len(q),7))
    print(json.dumps(tot,indent=2))
if __name__=='__main__':
    if len(sys.argv)>1:verify(Path(sys.argv[1]),[int(k)for k in sys.argv[2:]])
    else:verify()
