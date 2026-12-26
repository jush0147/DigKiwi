"""One legal first placement. Two rules. Empty intersection even with foresight."""
from public10 import *
from certs7 import paths
from itertools import permutations

def compatible(plans):
    choices={}
    for word,route in plans.items():
        for t,move in enumerate(route):
            assert choices.setdefault((t,word[:t]),move)==move
    return len(choices)

def run(build,dst):
    dst.mkdir(parents=True,exist_ok=True)
    i,o,d,c=next(v for v in old() if v[0]==60)
    assert o['locked']==24 and o['hold']=='Z' and pool(o)=='ISJL'
    words=suffix(pool(o))
    assert sorted(words)==sorted(''.join(p) for p in permutations('ISJL'))
    h,_,held,g,n,*cap=query(o,7)
    src=o['current']+''.join(o['next'])
    assert (h,src,cap)==('4578372','TILOTZ',[999,771,3])
    tok=c['move']
    raw=solve(build,[(o,d,2,2)],['full','proof'])
    short=dict(paths(raw,tok))
    assert set(short)==set('ISJL')
    tasks=[packet(o,7,mid=mid,choices=[tok]) for mid in (0,5)]
    loose,combined=parse10(compute(build,tasks,['full','proof']))
    plain=loose.paths[tok]
    job=tasks[0]
    hidden=(*job[:10],6,*job[10:])
    fixed,=parse10(subprocess.check_output([build/'postpone','proof','full'],text=True,input=encode([*rules(),hidden])))
    long=fixed.paths[tok]
    assert len(plain)==24
    for routes in (short,long):
        assert len({tuple(moves[:6]) for moves in routes.values()})==1
    assert set(long)==set(words) and scores(combined,tok)==[0]*4
    result=dict(i=i,observation=o,first=tok,holes=h,short=short,long=long,
                distinct_decisions=[compatible(x) for x in (short,long)])
    keys=[]
    first=None
    for j,plans in enumerate((short,long)):
        jobs=[(o,word,route) for word,route in plans.items()]
        branch={}
        for (_,word,route),(steps,height,hold) in zip(jobs,check(jobs),strict=True):
            if not first:first=steps[0]
            assert steps[0]==first and route[0]==tok
            assert steps[0]['cap']==[787,3] and steps[0]['digs']==1
            clocks=[k for k,v in enumerate(steps,1) if v['digs']]
            if j==0:assert clocks[:2]==[1,2] and len(clocks)==5 and clocks[-1]<=7
            else:assert clocks[4:]==[8,9,10]
            branch[word]=[v['keys'] for v in steps]
        compatible(branch)
        keys.append(branch)
    result['keys']=keys
    # Recompute the cap and outgoing Hold from the physical landing.
    (s,ng,nh),=check([(o,'',[tok])])
    assert (ng,nh)==(6,'Z')
    jobs=[(5,7,1,1,h,src+word,nh,ng,2,*first['cap']) for word in words]
    raw=subprocess.check_output([build/'outer10'],text=True,input=encode(jobs))
    upper={w:list(map(int,l.split())) for w,l in zip(words,raw.splitlines(),strict=True)}
    assert all(v[0]==0 for v in upper.values())
    result['geometry']=upper
    print('24 exclusions',sum(v[1] for v in upper.values()),'visits',sum(len(r) for z in keys for r in z.values()),'locks')
    (dst/'example.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
