"""Generate fixed prefixes or run identical decisions from them, one process at a time."""
import gzip,sys,json,subprocess,os,resource,hashlib,time
from pathlib import Path
here=Path(__file__).resolve().parent
bins=Path(sys.argv[1]).resolve()
split,task=sys.argv[2:4]
assert split in ('dev','test') and __debug__
assert not any(k.startswith(('P1_','NINE_','GEO_')) for k in os.environ)
root=here/split
root.mkdir(exist_ok=True)
def rows(raw):return list(map(json.loads,raw.splitlines()))
def one(i,arm,k):
    seed=int.from_bytes(hashlib.sha256(f'digkiwi/geometry-A/v1/{split}/{i}'.encode()).digest()[:8],'big')
    src=root/f'{i}-roll-0.gz'
    raw=b'' if arm=='roll' else gzip.decompress(src.read_bytes())
    cmd=[bins/('base' if arm=='roll' else arm.split('_')[0]),str(seed),'R6','skip-discarded']
    if raw: cmd+=['probe','batch=0']
    start=time.monotonic()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    p=subprocess.run(['prlimit','--cpu=90:90','--as=2147483648:2147483648','--',*cmd],input=raw,capture_output=True,
        env=dict(os.environ,GEO_MODE=arm))
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    log=dict(split=split,i=i,seed=str(seed),arm=arm,k=k,cpu=u.ru_utime+u.ru_stime-usage.ru_utime-usage.ru_stime,wall=time.monotonic()-start,status=p.returncode)
    with (root/'jobs.jsonl').open('a') as f:print(json.dumps(log),file=f)
    if p.returncode:raise RuntimeError(p.stderr[-1000:])
    h,*ts,end=rows(p.stdout)
    dst=root/f'{i}-{arm}-{k}.gz'
    dst.write_bytes(gzip.compress(p.stdout,mtime=0))
    if raw:
        ref=[r for r in rows(raw) if r.get('focus')]
        assert [t['turn'] for t in ts]==[r['turn'] for r in ref]
        for t,r in zip(ts,ref):
            assert t['proposal']==r['path'] and t['nodes']==r['nodes']
        if arm!='base' or k:
            _,*base,last=rows(gzip.decompress((root/f'{i}-base-0.gz').read_bytes()))
            assert len(base)==len(ts)
            for b,t in zip(base,ts):
                for key in ('draw','path','proposal','nodes','rows','hold','mask','q','deadline','cur','g','spawned','remaining','draws','profile'):
                    if key=='profile':
                        for v in (b,t):
                            for stage in v[key]['stages']:stage[1]=0
                    assert b[key]==t[key],(i,arm,key)
    print(i,arm,k,[t['turn'] for t in ts if t['focus']],sum(t['cpu_us'] for t in ts),end['image_peak_kib'] if 'image_peak_kib' in end else end.get('rss'),flush=True)
for i in range(4 if split=='dev' else 8):
    if task=='capture':
        one(i,'roll',0)
        one(i,'base',0)
    elif task=='pairs':
        for k in (1,2,3):
            arms=('base',sys.argv[4])
            for arm in (arms if (i+k)%2 else reversed(arms)):one(i,arm,k)
    else:one(i,task,0)
