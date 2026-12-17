"""Run A3 regressions then a fixed two-source J1 panel."""
import gzip,hashlib,json,os,resource,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
here=Path(__file__).resolve().parent
old=here.parent/'nine/geometry/bc4'
arms={'u':('off','root'),'w':('on','world'),'m':('off','margin'),'j':('on','margin')}
assert __debug__
def seed(i):
    return str(int.from_bytes(hashlib.sha256(f'DigKiwi/J1/uniform/1/{i}'.encode()).digest()[:8],'big'))
def read(root,i,mode,arm):
    h,*ts,end=map(json.loads,gzip.open(root/f'{mode}-{i}-{arm}.gz'))
    return h,ts,end
def stable(t):
    if 'profile' not in t:return t
    return dict(t,profile=dict(t['profile'],stages=[[s,n,v] for s,_,n,v in t['profile']['stages']]))
def one(task):
    i,mode,arm=task
    raw=gzip.decompress((old/f'{i}-base.gz').read_bytes()) if mode=='audit' else b''
    s=json.loads(raw.splitlines()[0])['args'][0] if raw else seed(i)
    kernel='reject' if raw else 'uniform'
    p=dst/f'{mode}-{i}-{arm}'
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    start=time.monotonic()
    child=subprocess.run(['prlimit','--cpu=1500:1500','--as=2147483648:2147483648','--',exe,s,kernel,mode,*arms[arm]],
        input=raw,stdout=subprocess.PIPE)
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    job=dict(i=i,seed=s,mode=mode,arm=arm,status=child.returncode,cpu=u.ru_utime+u.ru_stime-before.ru_utime-before.ru_stime,
        wall=time.monotonic()-start,peak_kib=u.ru_maxrss)
    p.with_suffix('.json').write_text(json.dumps(job)+'\n')
    p.with_suffix('.gz').write_bytes(gzip.compress(child.stdout,mtime=0))
    print(job,flush=True)
    child.check_returncode()
def common(x,y):
    a,b=x['panel'][0],y['panel'][0]
    for r,s in zip(a,b,strict=True):
        assert (r['root'],r['action'],r['stage1'])==(s['root'],s['action'],s['stage1'])
        assert r['scores'][:len(s['scores'])]==s['scores']
def verify(root):
    for i in range(2):
        t={k:read(root,i,'audit',k)[1] for k in arms}
        for a,b in [('u','w'),('m','j')]:
            assert list(map(stable,t[a]))==list(map(stable,t[b]))
        _,*ref,end=map(json.loads,gzip.open(old/f'{i}-off-audit.gz'))
        for x,y,r in zip(t['u'],t['m'],ref,strict=True):
            common(x,y)
            assert all(stable(x)[k]==stable(r)[k] for k in ('turn','path','top','nodes','profile','rows','mask','hold','q'))
            assert [[v['root'],v['scores']] for v in x['panel'][0]]==r['draw']['scores']
        print('verified',i,len(ref),flush=True)
if __name__=='__main__':
    dst=Path(sys.argv[1]).resolve()
    if len(sys.argv)==2:verify(dst);sys.exit()
    exe=Path(sys.argv[2]).resolve()
    dst.mkdir()
    (dst/'sha256').write_text(hashlib.sha256(exe.read_bytes()).hexdigest()+'\n')
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(one,[(i,'audit',a) for i in range(2) for a in arms]))
        verify(dst)
        list(pool.map(one,[(0,'161','u'),(0,'161','j'),(1,'161','j'),(1,'161','u'),(0,'full','j'),(1,'full','j')]))
