"""Frozen A4 panel. Run from repository root, one worker per process."""
import gzip, hashlib, json, os, resource, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
here=Path(__file__).resolve().parent
old=here.parent/'bc4'
assert __debug__
def read(p):
    return list(map(json.loads,gzip.open(p)))
def stable(t):
    d=dict(t)
    if 'profile' in t:
        d['profile']=dict(t['profile'],stages=[[s,n,v] for s,_,n,v in t['profile']['stages']])
    return d
def one(task):
    audit,i,mode=task
    raw=gzip.decompress((old/f'{i}-base.gz').read_bytes()) if audit else b''
    seed=json.loads(raw.splitlines()[0])['args'][0] if audit else str(int.from_bytes(
        hashlib.sha256(f'DigKiwi/A4/uniform/v1/{i}'.encode()).digest()[:8],'big'))
    arm='audit' if audit else '161'
    kernel='reject' if audit else 'uniform'
    execute(dst,exe,i,seed,kernel,arm,mode,raw).check_returncode()
def execute(dst,exe,i,seed,kernel,arm,mode,raw=b''):
    stem=dst/f'{arm}-{i}-{mode}'
    start=time.monotonic()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run(['prlimit','--cpu=1500:1500','--as=2147483648:2147483648','--',
        exe,seed,kernel,arm,mode],input=raw,stdout=subprocess.PIPE)
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    job=dict(i=i,seed=seed,mode=mode,kernel=kernel,arm=arm,status=p.returncode,
        cpu=u.ru_utime+u.ru_stime-before.ru_utime-before.ru_stime,wall=time.monotonic()-start,
        peak_kib=u.ru_maxrss)
    stem.with_suffix('.json').write_text(json.dumps(job)+'\n')
    stem.with_suffix('.gz').write_bytes(gzip.compress(p.stdout,mtime=0))
    print(job,file=sys.stderr,flush=True)
    return p
def check(audit):
    for i in range(2):
        for mode in ('off','verify' if audit else 'on'):
            stem=dst/f'{"audit" if audit else "161"}-{i}-{mode}'
            h,*ts,end=read(stem.with_suffix('.gz'))
            job=json.loads(stem.with_suffix('.json').read_text())
            assert h['cache']==mode and h['audit']==audit and h['seed']==job['seed'] and job['status']==0
            if audit:
                _,*ref,last=read(old/f'{i}-off-audit.gz')
                for t,r in zip(ts,ref,strict=True):
                    assert all(stable(r)[k]==v for k,v in stable(t).items()),(i,t['turn'],[k for k,v in stable(t).items() if stable(r)[k]!=v])
                assert all(last[k]==end[k] for k in ('status','pieces','cleared'))
            value=(dict(h,cache=None),list(map(stable,ts)),dict(end,cpu_us=None))
            if mode=='off':baseline=value
            else:assert value==baseline
        print('matched',i,len(ts),end,flush=True)
if __name__=='__main__':
    dst=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        exe=Path(sys.argv[2]).resolve()
        dst.mkdir()
        (dst/'sha256').write_text(hashlib.sha256(exe.read_bytes()).hexdigest()+'\n')
    for audit in (True,False):
        if len(sys.argv)>2:
            b='verify' if audit else 'on'
            with ProcessPoolExecutor(4) as pool:
                list(pool.map(one,[(audit,0,'off'),(audit,0,b),(audit,1,b),(audit,1,'off')]))
        check(audit)
