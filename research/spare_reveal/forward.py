"""Independent timing backup on literal forward paths. Also explore recovery with delay."""
from collections import Counter
from itertools import combinations
import sys,json
from records import games,emit
sys.path.insert(0,'../hidden_price')
from validate import words,weight,holes,replay

def expand(o,items,trial,stats):
    g=trial['g']
    W=words(o)
    last=holes(o)[g-1]
    assert trial['unit']==len(W)*(18-weight(last))*272
    for z in items:
        w,r=z['w'],z['R']
        assert w in W and r!=last
        assert z['early']|z['mask']==z['mask']
        d=0
        history=[]
        since=None
        for j,m in enumerate(z['stem'],1):
            if m&31:
                assert since is None
                since=d
            else:d+=1
            history.append((m,j,d,0 if since is None else d-since+1))
        assert d==g+1 and z['jR']<=z['jS']<len(history)
        for s in range(10):
            if not(z['mask']>>s&1):continue
            assert s!=r
            mass=weight(r)*weight(s)*272//(18-weight(r))
            e=mass*(z['early']>>s&1)
            stats['stemWorlds']+=1
            yield history,w,r,s,z['jR'],z['jS'],e,mass

def solve(node,menus):
    # At the leaves each observation identifies one world. Else keep
    # distinct action scores, including losing continuations as implicit zeros.
    if None in node:
        assert len(node)==1
        return node
    scores={}
    for m,branches in node.items():
        replies=[solve(v,menus)for v in branches.values()]
        best=[list(map(max,zip(*row.values())))for row in replies]
        v=list(map(sum,zip(*best)))
        if menus and m&31:
            choices=set().union(*replies)
            assert 1<=len(choices)<=5 and None not in choices
            assert all(k&31==0 for k in choices)
            for n in range(1,len(choices)):
                v[2+n]=max(sum(max(row.get(x,(0,0))[1]for x in menu)for row in replies)
                          for menu in combinations(choices,n))
        scores[m]=v
    return scores

def backup(worlds,g,letter,holes,delay=0):
    trie={}
    menus=letter and holes==2 and delay==0
    for history,w,r,s,jr,js,e,l in worlds:
        a=trie
        for m,j,d,age in history:
            # Once the prep is locked age=1, then age=2 after the next dig.
            active=age>delay
            label=(w[:j if letter and active else d],
                   r if j>=jr and (d>=g-2 or (active and holes>=1))else -1,
                   s if j>=js and (d>=g-1 or (active and holes>=2))else -1)
            a=a.setdefault(m,{}).setdefault(label,{})
            if label==(w,r,s)and not(menus and m&31):break
        assert label==(w,r,s)
        v=[e,l,e+l]+([l]*5 if menus else [])
        a[None]=list(map(max,v,a.get(None,v)))
    return solve(trie,menus)

def check(o,items,trial,stats):
    worlds=list(expand(o,items,trial,stats))
    g=trial['g']
    p,r,h,w,x,f=[backup(worlds,g,a,b)for a in (False,True)for b in range(3)]
    assert set(f)=={m for m,v in trial['head']}
    for m,v in trial['head']:
        assert v==[f[m][0],p[m][1],r[m][1],h[m][1],w[m][1],x[m][1],f[m][1],
                   p[m][2],f[m][2],*f[m][3:]]
    b=trial['best']
    assert b==[max([0]+[v[j]for _,v in trial['head']])for j in range(14)]
    # Exploratory: restore all accelerated signals after j restricted replies.
    curve=[b[6]]
    for delay in range(1,g):
        score=backup(worlds,g,True,2,delay)
        curve.append(max([0]+[v[1]for v in score.values()]))
        if delay==1:assert all(v[1]==f[k][3]for k,v in score.items())
    assert curve[-1]==b[1] and curve[1]==b[9] and sorted(curve,reverse=True)==curve
    stats['openings']+=len(f)
    stats['windows']+=1
    return curve+[curve[-1]]*(5-g)

if __name__=='__main__':
    stats=Counter()
    rows=[]
    for i,end,obs,trials in games():
        q,h={},{}
        stats['locks']+=replay(obs,100-end['cleared'],q,h)
        assert all(h[j]!=h[j-1]for j in range(1,len(h)))
        assert all(len(set(q[k]for k in range(j,min(j+7,len(q)))))==min(7,len(q)-j)for j in range(0,len(q),7))
        stats['games']+=1
        for trial in trials:
            z=json.loads(next(sys.stdin))
            assert z['i']==i and z['t']==trial['t']
            stats['paths']+=z['paths']
            curve=check(obs[z['t']][0],z['items'],trial,stats)
            rows.append(dict(i=i,t=z['t'],unit=trial['unit'],**{f'd{j}':v for j,v in enumerate(curve)}))
    assert not sys.stdin.read().strip()
    emit(sys.argv[1],rows)
    print(json.dumps(stats,indent=2))
