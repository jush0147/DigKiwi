"""Forward-path check of every score using literal public histories."""
import json,sys
from collections import defaultdict,Counter
from records import games
sys.path.insert(0,'../hidden_price')
from validate import words,weight,holes,replay

# Keep an action for each history until all relevant signals have arrived.
# At that point every surviving scenario can finish as early as possible.
def check(o,items,trial,stats):
    joint,choice=trial['joint'],trial['choice']
    G=joint['g']
    W=words(o)
    last=holes(o)[G-1]
    assert joint['unit']==len(W)*(18-weight(last))*272
    trie={}
    for route in items:
        w,R=route['w'],route['R']
        assert w in W and R!=last
        for s in range(10):
            if not(route['mask']>>s&1):continue
            assert s!=R
            mass=weight(R)*weight(s)*272//(18-weight(R))
            early=route['early']>>s&1
            after=int(not route['prep'])
            park=int(after or route['clear'] or route['park'])
            k=max(route['jS'],len(w))
            assert k<=G
            a=trie
            for j in range(1,k+1):
                obs=(w[:j],R if j>=route['jR']else -1,s if j>=route['jS']else -1)
                a=a.setdefault(route['stem'][j-1],{}).setdefault(obs,{})
            # A known scenario may have several witnesses for each event.
            value=[mass*x for x in [early,after,park,1]+[early+1]*G]
            a[None]=list(map(max,value,a.get(None,value)))
            stats['stemWorlds']+=1
    def solve(t,d):
        if None in t:
            assert len(t)==1
            return t[None]
        rows=[list(map(sum,zip(*(solve(x,d+1)for x in branches.values()))))for branches in t.values()]
        v=list(map(max,zip(*rows)))
        for j in range(1,d+1):v[3+j]=v[0]+v[3]
        return v
    heads={k:list(map(sum,zip(*(solve(x,1)for x in children.values()))))for k,children in trie.items()}
    before=dict(choice['head']+choice['refined'])
    assert set(heads)=={k for k,v in joint['head']}
    for k,v in joint['head']:
        other=heads[k]
        assert v==other[:2]+[other[3]]+other[3:]
        assert before[k][:3]==other[:3] and before[k][3]>=other[3]
    stats['openings']+=len(heads)
    stats['windows']+=1

if __name__=='__main__':
    stats=Counter()
    for i,end,obs,trials in games():
        q,h={},{}
        stats['locks']+=replay(obs,100-end['cleared'],q,h)
        assert all(h[j]!=h[j-1]for j in range(1,len(h)))
        assert all(len(set(q[k]for k in range(j,min(j+7,len(q)))))==min(7,len(q)-j)for j in range(0,len(q),7))
        stats['games']+=1
        for trial in trials:
            z=json.loads(next(sys.stdin))
            assert z['i']==i and z['t']==trial['joint']['t']
            stats['paths']+=z['paths']
            check(obs[z['t']][0],z['items'],trial,stats)
    assert not sys.stdin.read().strip()
    print(json.dumps(stats,indent=2))
