"""Check an explicit conflict even under unconstrained movement."""
from follow7 import *

def demand(n,k):
    prev=0
    bits=''
    for i in range(1,8):
        x=max(0,i-2,min(n,i-(k-n)))
        assert 0<=x-prev<=1
        bits+=str(x-prev)
        prev=x
    return bits

def paths(raw,token):
    matched=False
    for line in raw.splitlines():
        if line.startswith('W '):
            if matched:
                _,p,*route=line.split()
                assert token==route[0]
                yield p,route
        elif line!='@':matched=token==line.split()[1]

def collect(build,folder):
    src=defaultdict(list)
    for r in csv.DictReader((folder/'losses.csv').open()):
        if r['kind']=='trade' and int(r['shared']) and not int(r['max_upper']):
            src[int(r['i'])].append(r)
    cases=[];probe=[];play=[]
    for i,tape in tapes(OLD):
        for r in src[i]:
            n,k,t=map(int,(r['need'],r['limit'],r['u']))
            token=r['example']
            o,d=(tape[t][z] for z in ('observation','decision'))
            h,_,held,g,num,*cap=query(o,5)
            src6=o['current']+''.join(o['next'])
            draws=sorted(set(s[0] for s in words(o)))
            case=dict(i=i,t=t,need=n,limit=k,action=token,demand=demand(n,k),draws=draws,
                      holes=h,src=src6,hold=held,cap=cap,g=g)
            cases.append(case)
            for p in draws:probe.append((case['demand'],h,src6+p,held,num,*cap))
            job=(*request(o,d,n,k),n,k-n)
            early=subprocess.check_output([build/'action','guard','proof','full'],text=True,input=encode([*rules(),job]))
            (_,path),=paths(early,token)
            assert len(path)<=k
            play.append((o,'',path))
            case['early']=path
            late=solve(build,[(o,d)],['full','proof'])
            routes=dict(paths(late,token))
            assert sorted(routes)==draws
            case['late']=routes
            for p in draws:play.append((o,p,routes[p]))
    raw=subprocess.check_output([build/'outer7'],input=encode(probe),text=True)
    results=iter(raw.splitlines())
    games=check(play)
    for c in cases:
        steps,_,_=next(games)
        assert sum(s['digs'] for s in steps)==c['need']
        c['early_keys']=[s['keys'] for s in steps]
        c['late_keys']={}
        c['outer']={}
        for p in c['draws']:
            steps,_,_=next(games)
            assert sum(s['digs'] for s in steps)==5 and len(steps)<=7
            assert sum(s['digs'] for s in steps[:c['limit']])<c['need']
            assert steps[0]['keys']==c['early_keys'][0]
            c['late_keys'][p]=[s['keys'] for s in steps]
            c['outer'][p]=list(map(int,next(results).split()))
    assert next(results,None) is None and next(games,None) is None
    passed=[c for c in cases if all(not v[0] for v in c['outer'].values())]
    print(len(cases),len(passed),len(probe),len(play),sum(len(p) for o,x,p in play),sum(v[1] for c in cases for v in c['outer'].values()))
    print(passed[0])
    (folder/'conflicts.json').write_text(json.dumps(cases,indent=1)+'\n')

if __name__=='__main__':collect(*map(Path,sys.argv[1:]))
