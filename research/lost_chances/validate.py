"""Separate simulator verification for all covered scenarios and shadow paths."""
import sys,json
from itertools import permutations
from collections import Counter
from report import games
sys.path.insert(0,'../prefix_gates')
from verify_keys import replay,advance,holes,TYPES,checkstep

def verify(o,q,keys,path,D,prefix=None):
    a=o
    H=holes(o)
    for j,(k,s) in enumerate(zip(keys,path,strict=True)):
        assert 1<=len(k)<=40 and k[-1]=='HD'
        if prefix is not None:
            idx=(j,q[6:6+j])
            assert prefix.setdefault(idx,k)==k
        b=advance(a,k,q[j:],H[o['remaining']-a['remaining']:])
        checkstep(a,b,s,k)
        assert o['remaining']-b['remaining']<D or j+1==len(keys)
        a=b
    assert o['remaining']-a['remaining']==D
    return len(keys)

def main(paths):
    info={}
    for f in paths:
        for v in map(json.loads,open(f)):
            assert v['i']not in info
            info[v['i']]=v
    tot=Counter()
    for i,s,tr,end,data in games():
        q,gar={},{}
        tot['wideLocks']+=replay([(v['observation'],v['decision']['inputs'])for v in tr],100-end['cleared'],q,gar)
        assert all(len(set(q[t]for t in range(k,min(k+7,len(q)))))==min(7,len(q)-k)for k in range(0,len(q),7))
        assert all(gar[j]!=gar[j-1]for j in range(1,len(gar)))
        page=info.pop(i)
        policies=iter(page['policies'])
        for v in data['windows']:
            tot['windows']+=1
            t=v['t'];o=tr[t]['observation']
            if not v.get('missing'):
                assert v['actual']==''.join(q[j]for j in range(t+7,t+8+v['m']))
            if not v['v']:continue
            group=next(policies)
            assert group['t']==t and set(group['keys'])==set(v['policy'])
            prefix={}
            D=v['m']+5
            for word,p in v['policy'].items():
                assert sorted(word[:-1])==sorted(v['pool'])
                assert len(p)<=D+2
                stream=o['current']+''.join(o['next'])+word+TYPES.replace(word[-1],'')+TYPES
                tot['policyLocks']+=verify(o,stream,group['keys'][word],p,D,prefix)
                tot['won']+=1
            if group['backup']:
                w=v['actual']
                stream=o['current']+''.join(o['next'])+w+TYPES.replace(w[-1],'')+TYPES
                tot['backupLocks']+=verify(o,stream,group['backup'],v['backup'],D)
                tot['backups']+=1
        assert next(policies,None)is None
        it=iter(page['calls'])
        for job in data['jobs']:
            for c in job['calls']:
                if 'path'not in c:continue
                o=tr[c['t']]['observation']
                stream=o['current']+''.join(o['next'])+TYPES
                codes=[p*4096+r*512+x*32+y+1 for p,r,x,y in c['path']]
                assert len(codes)<=c['L']
                tot['checkLocks']+=verify(o,stream,next(it),codes,c['D'])
                tot['paths']+=1
        assert next(it,None)is None
    assert not info
    print(json.dumps(tot,indent=2))

if __name__=='__main__':main(sys.argv[1:])
