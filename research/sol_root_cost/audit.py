"""Independently check public state, root matching, bound, and conditional traces."""
from collect import *
from collections import Counter
sys.path.insert(0,str(HERE.parent/'sol_budget_cut'))
from verify import resource_margin,possible
from check import lock,BAG


def apply(o,cmd):
    assert not o['deadline'] and len(o['rows'])<19
    rows=[''.join(('G' if i<o['g'] else '#') if x>>j&1 else '.' for j in range(10))
          for i,x in enumerate(o['rows'])]
    hold=cmd[0]=='Hold'
    q=o['q']
    h=o['h']
    if h is None and hold:
        played,newh=q[1],q[0]
        keys=cmd[1:]
    else:
        played,newh=(h,q[0]) if hold else (q[0],h)
        keys=cmd[1:] if hold else cmd
    after,_=lock(rows,'T',BAG[played],keys)
    post=[sum(int(c!='.')<<i for i,c in enumerate(line)) for line in after]
    d=o['g']-sum('G' in r for r in after)
    diff=sum(x.bit_count() for x in o['rows'])+4-sum(x.bit_count() for x in post)
    assert diff%10==0 and 0<=d<=min(1,diff//10)
    return post,newh,d,diff//10,int(played!=1 and d==0)


def transition(o,cmd,nxt):
    post,h,d,l,z=apply(o,cmd)
    g=o['g']-d
    add=9-g if not l else int(d and g<3)
    if nxt:
        assert nxt['rows'][add:]==post and nxt['g']==g+add and nxt['h']==h
        assert nxt['r']==o['r']-d and nxt['n']==o['n']+1
        assert all(a!=b for a,b in zip(nxt['rows'],nxt['rows'][1:nxt['g']]))
        assert all(a.bit_count()==9 for a in nxt['rows'][:nxt['g']])
        count=1+int(o['h'] is None and h is not None)
        assert nxt['q'][:-count]==o['q'][count:]
        mask=o['mask']
        for p in nxt['q'][-count:]:
            assert mask>>p&1
            mask=(mask^(1<<p)) or 127
        assert mask==nxt['mask']
    return l,d,z,add


def verify_set(row,stats):
    o=row['o']
    cs=row['set']
    eligible=12<=o['n']<=55 and o['h'] is not None and o['g']>=6 and (
        len(o['rows'])<=o['g']+5 and resource_margin(o)>=10 and not o['deadline'])
    assert bool(cs)==eligible
    if not cs:
        assert row['choice'] is None
        return
    stats['eligible']+=1
    stats['multiple']+=len(cs)>1
    assert len(cs)<=5 and cs[0]['cmd']==row['inc']
    assert len(set(tuple(c['post']) for c in cs))==len(cs)
    for j,c in enumerate(cs):
        post,h,d,l,z=apply(o,c['cmd'])
        if not j:
            ref=h,d,l,z,c['cmd'][0]=='Hold'
        assert ref==(h,d,l,z,c['cmd'][0]=='Hold')
        assert c['post']==post and c['root_z']==z
        tests=c['tests']
        assert 1<=len(tests)<=3 and all(a=='Excluded' for a,_ in tests[:-1])
        last=tests[-1][0]
        assert last!='Excluded' or len(tests)==3
        assert c['lb']==z+len(tests)-(last!='Excluded')
        stats['candidates']+=1
        stats[last]+=1
        if last=='Unknown':
            assert tests[-1][1]==50000
        assert all(nodes<=50000 for _,nodes in tests)
        # Re-prove the strongest negative for every candidate in a triggered set.
        if row['choice'] and c['lb']>z:
            child=dict(o,g=o['g']-d,rows=post,h=h,q=o['q'][1:])
            assert not possible(child,5,allowance=c['lb']-z-1)[0]
            stats['negative_replayed']+=1
    stats['different_lb']+=len(set(c['lb'] for c in cs))>1
    alt=[j for j,c in enumerate(cs) if c['tests'][-1][0]=='Open' and c['lb']<cs[0]['lb']]
    if alt and cs[0]['tests'][-1][0]!='Unknown':
        best=min(alt,key=lambda j:cs[j]['lb'])
        ctrl=next((j for j,c in enumerate(cs) if j and c['lb']>=cs[0]['lb'] and
                   c['tests'][-1][0]!='Unknown'),None)
        assert row['choice']==[best,ctrl]
    else:
        assert row['choice'] is None


def audit(split):
    stats=Counter()
    for i in range(1,COUNTS[split]+1):
        r=json.load(gzip.open(file(split,i)))
        assert r['seed']==seed(split,i)
        history=r['prefix']
        end=history[-1]
        for j,row in enumerate(history):
            assert row['o']['n']==j
            verify_set(row,stats)
            if j+1<len(history):
                assert row['choice'] is None
                transition(row['o'],row['inc'],history[j+1]['o'])
        if not end['choice']:
            assert len(history)==56 and not r['results']
            continue
        stats['trigger']+=1
        arms=[a for a in [0,*end['choice']] if a is not None]
        assert len(r['results'])==4
        for j,w in enumerate(r['results']):
            assert w['world']==r['seed']+10000000+10*i+j
            common={}
            for a,trace in zip(arms,w['arms'],strict=True):
                c=end['set'][a]
                assert len(trace)==18 and trace[0][:2]==[end['o'],c['cmd']]
                z=0
                for t,(o,cmd,l,d,total,add) in enumerate(trace):
                    assert o['q']==w['arms'][0][t][0]['q']
                    next_obs=trace[t+1][0] if t<17 else None
                    lines,dug,cost,added=transition(o,cmd,next_obs)
                    z+=cost
                    assert (l,d,total,add)==(lines,dug,z,added)
                    spawned=100-o['r']+o['g']
                    for ix,mask in enumerate(o['rows'][:o['g']]):
                        assert common.setdefault(spawned-ix,mask)==mask
                    if t==5:
                        assert z>=c['lb']
                    stats['rollout_locks']+=1
    print(split,dict(stats))
    return stats


if __name__=='__main__':
    assert __debug__
    for name in sys.argv[1:] or ['dev','val']:
        audit(name)
