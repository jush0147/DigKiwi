"""Post-hoc same-image crossover, restricted to the eight preselected decisions."""
import json,gzip,sys,subprocess,os,resource,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from analyze import stable,root
assert __debug__
def run(k):
    i=k//2
    cores=sorted(os.sched_getaffinity(0))
    core=cores[k]
    os.sched_setaffinity(0,{core})
    raw=gzip.decompress((root/f'{i}-base.gz').read_bytes())
    seed=json.loads(raw.splitlines()[0])['args'][0]
    for j,arm in enumerate(('off','cache') if k%2==0 else ('cache','off')):
        start=time.monotonic()
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        p=subprocess.run(['prlimit','--cpu=300:300','--as=2147483648:2147483648','--',
            Path(sys.argv[1]).resolve()/'full-audit',seed,'A','probe'],input=raw,stdout=subprocess.PIPE,
            env=dict(os.environ,GEO_MODE=arm))
        u=resource.getrusage(resource.RUSAGE_CHILDREN)
        row=dict(i=i,arm=arm,core=core,order=j,cpu=u.ru_utime+u.ru_stime-before.ru_utime-before.ru_stime,
            wall=time.monotonic()-start,status=p.returncode)
        path=root/f'pair-{k}-{arm}'
        path.with_suffix('.json').write_text(json.dumps(row)+'\n')
        p.check_returncode()
        path.with_suffix('.gz').write_bytes(gzip.compress(p.stdout,mtime=0))
def load(name):
    _,*ts,end=map(json.loads,gzip.open(root/(name+'.gz')))
    return ts
if __name__=='__main__':
    if len(sys.argv)>1:
        assert not any(k.startswith(('NINE_','P1_','GEO_')) for k in os.environ)
        with ProcessPoolExecutor(4) as pool:list(pool.map(run,range(4)))
    total=[0,0]
    for k in range(4):
        cpu=[]
        ref=load(f'{k//2}-cache_verify-audit')
        for j,a in enumerate(('off','cache')):
            ts=load(f'pair-{k}-{a}')
            assert list(map(stable,ts))==list(map(stable,ref))
            if j:assert all(t['geo']==dict(r['geo'],checked=0) for t,r in zip(ts,ref))
            cpu.append(sum(t['cpu_us'] for t in ts))
            total[j]+=cpu[-1]
        print('pair',k,cpu,100*(1-cpu[1]/cpu[0]))
    print('pooled',total,100*(1-total[1]/total[0]))
    for tail in (False,True):
        x,y=[sum(t['cpu_us'] for k in range(4) for t in load(f'pair-{k}-{a}') if t['terminal']==tail) for a in ('off','cache')]
        print('audit tail',tail,x,y,100*(1-y/x))
        for i in (0,1):
            ref=[t['geo'] for t in load(f'{i}-cache') if t['terminal']==tail]
            print('whole game',i,'hits',sum(g['hits'] for g in ref),'probes',sum(g['probes'] for g in ref))
