"""Lower certificates for game 19 and replay audit of the matching online table."""
from debt import roots,TYPES,Path,sys,json,placements,strip,options,holes
from witness import advance
from collections import Counter
from functools import cache

root=roots[3]
o=root['o']
assert root['game']==19 and root['t']==48 and root['pool']=='L'
q=o['current']+''.join(o['next'])+'L'
h=holes(o)
assert q=='OTJZSIL' and o['hold']=='Z' and h[:7]==[1,0,5,4,0,5,6]
assert o['rows'][9:]==[1016]+[0]*10


def support(word,goal):
    # Deliberately grant all supported placements without entry or ceiling limits.
    @cache
    def dfs(a,r,t,d):
        if d==goal:return Counter({(t,a,r):1})
        if len(word)-t<goal-d:return Counter()
        cur=word[t]
        result=Counter()
        for p,u in sorted({(cur,r),(r,cur)}):
            for dig in range(int(len(word)-t==goal-d),2):
                for b,_ in placements(a,h[d],p,dig):
                    result.update(dfs(b,u,t+1,d+dig))
        return result
    out=dfs((1016,),'Z',0,0)
    return dict(word=word,digs=goal,states=dfs.cache_info().misses,
                endpoints=[dict(t=t,cap=a,hold=r,paths=n) for (t,a,r),n in sorted(out.items())])


def audit(path):
    data=json.load(open(path))
    assert len(data['tests'])==210
    for v in [data['sprint'],*data['tests']]:
        s=o
        w=q+v['bag']+TYPES
        digs=[]
        for j,step in enumerate(v['steps']):
            b=advance(s,step['keys'],w[j:],h[o['remaining']-s['remaining']:])
            assert step['piece']==(s['hold'] if step['keys'][0]=='Hold' else s['current'])
            assert s['remaining']-b['remaining']==step['digs']
            assert [r for r in b['rows'][b['garbage_rows']:] if r]==step['cap']
            if step['digs']:digs.append(j+1)
            s=b
        if 'pair' in v:
            assert digs[5]==(9 if v['pair']=='OS' else 8)
            assert digs[6]==(10 if v['pair']=='OS' else 9)
        else:
            assert digs[5]==7 and s['hold']=='O'
    all6=support(q,6)
    assert all6['endpoints']==[dict(t=7,cap=(361,49,1),hold='O',paths=1)]
    failed=[support(q+p,7) for p in TYPES]+[support(q+'OS',7)]
    assert all(not v['endpoints'] for v in failed)
    # An independent mechanical check of the two-row counting argument.
    layer={(361,49)}
    sizes=[]
    for n in range(1,5):
        layer={b for a in layer for p in TYPES for b in options(a,p) if strip(b,6)<=4-n}
        sizes.append(len(layer))
    assert not layer
    return dict(six=all6,infeasible=failed,projected_sizes=sizes,
                by_time=Counter(len(v['steps']) for v in data['tests']))

if __name__=='__main__':print(json.dumps(audit(sys.argv[1]),indent=2))
