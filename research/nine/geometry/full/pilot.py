"""Fixed A1 development prefixes. Modes share both landing table and world draws."""
from pathlib import Path
import json,gzip,os,sys,subprocess,resource,time
here=Path(__file__).resolve().parent
dev=here.parent/'dev'
root=here/'pilot'
arms=['cache','touch','template']
assert __debug__
def read(path):
    _,*rows,end=map(json.loads,gzip.open(path))
    return rows
def stable(t):
    d={k:v for k,v in t.items() if k not in ('cpu_us','wall_us','geo')}
    d['profile']=dict(t['profile'],stages=[[a,c,n] for a,_,c,n in t['profile']['stages']])
    return d
def one(i,arm,k,run):
    path=root/f'{i}-{arm}-{k}.gz'
    if run:
        raw=gzip.decompress((dev/f'{i}-roll-0.gz').read_bytes())
        seed=json.loads(raw.splitlines()[0])['args'][0]
        exe='cache' if arm=='cache' else 'full-pilot'
        start=time.monotonic()
        p=subprocess.run(['prlimit','--cpu=90:90','--as=2147483648:2147483648','--',Path(sys.argv[1]).resolve()/exe,
                seed,'R6','skip-discarded','probe','batch=0'],input=raw,stdout=subprocess.PIPE,env=dict(os.environ,GEO_MODE=arm))
        u=resource.getrusage(resource.RUSAGE_CHILDREN)
        with (root/'jobs.jsonl').open('a') as f:
            print(json.dumps(dict(i=i,arm=arm,k=k,cumulative_cpu=u.ru_utime+u.ru_stime,wall=time.monotonic()-start,status=p.returncode)),file=f)
        p.check_returncode()
        path.write_bytes(gzip.compress(p.stdout,mtime=0))
    ts=read(path)
    ref=read(dev/f'{i}-cache_verify-0.gz')
    assert list(map(stable,ts))==list(map(stable,ref))
    for t,r in zip(ts,ref):
        g=t['geo']
        assert {key:v for key,v in g.items() if key not in ('checked','steps')}=={key:v for key,v in r['geo'].items() if key!='checked'}
        if k==0:assert g['checked']==g['calls'] and g['steps'][0]>0
    return ts
if __name__=='__main__':
    run=len(sys.argv)>1
    root.mkdir(exist_ok=True)
    if run:
        assert not any(k.startswith(('NINE_','P1_','GEO_')) for k in os.environ)
        assert not (root/'jobs.jsonl').exists()
    checks=[0]*5
    for i in range(4):
        for arm in arms[1:]:
            for t in one(i,arm+'_verify',0,run):
                if arm=='template':checks=[a+b for a,b in zip(checks,t['geo']['steps'])]
    print('checks',checks,flush=True)
    costs={a:[0]*4 for a in arms}
    for i in range(4):
        for k in range(1,4):
            for j in range(3):
                a=arms[(i+k+j)%3]
                costs[a][i]+=sum(t['cpu_us'] for t in one(i,a,k,run))
        print(i,costs,flush=True)
    for a in arms:print(a,sum(costs[a]),100*(1-sum(costs[a])/sum(costs['cache'])))
