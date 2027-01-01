"""Frozen panel harness adapted from #421, with separate registers and timings."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime,timezone
from hashlib import sha256
import json,gzip,subprocess,sys,time,secrets,runpy
root=Path(__file__).resolve().parent
old=runpy.run_path(str(root.parent/'return_path'/'panel.py'))
git=old['git']
src=root/'blind'
reg='research/lost_chances/blind/draw.json'
N=96
def check(m):
    seeds=m['seeds']
    assert len(set(seeds))==len(seeds)==N
    # The inherited exclusion checker accepts exactly 64 entries.
    for batch in (seeds[:64],seeds[-64:]):
        old['old'].prev.disjoint(batch,m['freeze'])
    for f in [*root.parent.glob('*/blind/draw.json'),root.parent/'stream_cost/confirm/draw.json']:
        if f.parent!=src:
            assert set(seeds).isdisjoint(map(str,json.loads(f.read_bytes()).get('seeds',[]))),f

def draw(binary):
    assert not src.exists() and not git('status','--porcelain')
    m=dict(freeze=git('rev-parse','HEAD').decode().strip(),
           utc=datetime.now(timezone.utc).isoformat(),binary=sha256(binary.read_bytes()).hexdigest(),
           seeds=[str(secrets.randbits(64))for _ in range(N)])
    src.mkdir()
    (src/'draw.json').write_text(json.dumps(m,indent=2)+'\n')
    check(m)

def read(k):
    return [json.loads(row)for row in gzip.open(src/(k+'.jsonl.gz'))]

def dump(k,items):
    with (src/(k+'.jsonl.gz')).open('xb') as f:
        f.write(gzip.compress(b''.join(json.dumps(v,separators=(',',':')).encode()+b'\n' for v in items),mtime=0))

def worker(i,seed,binary,prev):
    if binary:
        buf=subprocess.check_output([binary,'--strategy','wide','--seed',seed,'--limit','240','--trace'])
    else:buf=b''.join(json.dumps(v).encode()+b'\n' for v in prev[i])
    trace=[json.loads(v)for v in buf.splitlines()]
    assert trace[-1]['seed']==seed
    a=subprocess.check_output(['node','--max-old-space-size=3072',root/'evaluate.mjs',str(i)],input=buf)
    return trace,json.loads(a)

def play(mode,binary):
    meta=json.loads((src/'draw.json').read_bytes())
    check(meta)
    if mode=='play':
        assert not git('status','--porcelain')
        assert git('show','HEAD:'+reg)==(src/'draw.json').read_bytes()
        assert not git('diff','--name-only',meta['freeze'],'HEAD','--','.',':!'+reg)
        assert sha256(binary.read_bytes()).hexdigest()==meta['binary']
    else:
        prev=read('wide')
        scores=read('measure')
        assert len(prev)==len(scores)==N
    start=time.monotonic()
    got=[None]*N
    with ThreadPoolExecutor(4) as ex:
        tasks={ex.submit(worker,i,seed,binary,prev if mode=='audit' else None):i for i,seed in enumerate(meta['seeds'])}
        for idx,fut in enumerate(as_completed(tasks),1):
            i=tasks[fut]
            a,b=got[i]=fut.result()
            if mode!='play':
                for r in a+prev[i]:r.pop('wall_us',None)
                for result in (b,scores[i]):
                    for r in result['windows']:del r['ms']
                    for job in result['jobs']:
                        for step in job['calls']:
                            del step['ms'],step['geomMs']
                assert a==prev[i] and b==scores[i]
            print(idx,i,len(b["windows"]),round(time.monotonic()-start,2),flush=True)
    if mode=='play':
        dump('wide',[r[0]for r in got])
        dump('measure',[r[1]for r in got])

if __name__=='__main__':
    mode=sys.argv[1]
    assert mode in ('draw','play','audit','repeat')
    binary=Path(sys.argv[2]).resolve() if mode!='audit' else None
    if mode=='draw': draw(binary)
    else:play(mode,binary)
