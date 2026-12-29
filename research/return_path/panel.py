"""Simulator-only scheduling. The public decision function takes one state at a time."""
import json,gzip,secrets,sys,time,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'visible_cost'))
import run_panel as old
git=old.git
N=64
src=HERE/'blind'
reg='research/return_path/blind/draw.json'
def read(p):return json.loads(gzip.decompress(p.read_bytes()))
def dump(p,data):
    buf=data if isinstance(data,bytes) else json.dumps(data,separators=(',',':')).encode()
    with p.open('xb')as f:f.write(gzip.compress(buf,mtime=0))
def check(s,rev):
    assert len(s)==len(set(s))==N
    old.prev.disjoint(s,rev)
    for f in [*HERE.parent.glob('*/blind/draw.json'),HERE.parent/'stream_cost/confirm/draw.json']:
        if src!=f.parent:assert set(s).isdisjoint(map(str,json.loads(f.read_bytes()).get('seeds',[]))),f
def hashes(b):
    return {n:sha256((b/n).read_bytes()).hexdigest()for n in ('digkiwi-play','switch-host','return-host')}
def draw(b):
    assert not src.exists()and not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    h=hashes(b)
    s=[str(secrets.randbits(64)) for i in range(N)]
    check(s,rev)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),binaries=h,seeds=s)
    src.mkdir()
    (src/'draw.json').write_text(json.dumps(m,indent=2)+'\n')
def public(b,rows):
    request=''.join(json.dumps([v['observation'],v['decision']])+'\n'for v in rows)
    response=subprocess.check_output(['node',HERE/'policy.mjs',b/'switch-host'],input=request,text=True)
    assert len(response.splitlines())==len(rows)
    return list(zip(*(json.loads(line)for line in response.splitlines())))
def slots(rows,policy):
    todo=[]
    skip=False
    for r,f in zip(rows,policy,strict=True):
        if skip:
            skip=False
            continue
        o=r['observation']
        if f and f['take']>=0:
            v=f['offers'][f['take']]
            todo.append(dict(o=o,keys=v['keys'],lookup=dict(zip(f['pool'],v['lookup'],strict=True))))
            skip=True
        else:todo.append(dict(o=o,keys=r['decision']['inputs']))
    assert not skip
    return todo
def game(mode,b,d,i,seed):
    name=f'{i:02}'
    trace=name+'.jsonl.gz'
    choices=name+'.json.gz'
    if mode=='dev':raw=gzip.decompress((HERE.parent/'exit_control/blind'/trace).read_bytes())
    else:raw=subprocess.check_output([b/'digkiwi-play','--strategy','wide','--seed',seed,'--limit','240','--trace'])
    *rows,end=map(json.loads,raw.splitlines())
    assert end['seed']==seed and end['source']=='reject' and end['bound'] is None and end['limit']==240 and end['strategy']=='wide'
    plan,clock=public(b,rows)
    job=dict(seed=seed,slots=slots(rows,plan))
    arm=json.loads(subprocess.check_output([b/'return-host'],input=json.dumps(job)+'\n',text=True))
    assert arm['remaining']==100-end['cleared']and arm['pieces']==end['pieces']
    if mode=='repeat':
        assert read(src/choices)==[list(plan),arm]
        expect=list(map(json.loads,gzip.decompress((src/trace).read_bytes()).splitlines()))
        for v in [*expect,*rows,end]:v.pop('wall_us',None)
        assert expect==[*rows,end]
    dump(d/trace,raw)
    dump(d/choices,[plan,arm])
    dump(d/(name+'.clock.gz'),clock)
    if mode=='dev':print(name,len(rows),sum(bool(v)for v in plan),sum(bool(v and v['offers'])for v in plan),len(rows)-len(job['slots']),flush=True)
def run(mode,b,d):
    assert mode in ('play','repeat','dev')
    if mode=='dev':
        m=json.loads((HERE.parent/'exit_control/blind/draw.json').read_bytes())
        m['seeds']=m['seeds'][:4]
    else:
        m=json.loads((src/'draw.json').read_bytes())
        check(m['seeds'],m['freeze'])
    if mode=='play':
        assert not git('status','--porcelain')and hashes(b)==m['binaries']
        assert git('show','HEAD:'+reg)==(src/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    else:
        d.mkdir(parents=True)
        (d/'draw.json').write_text(json.dumps(m,indent=2)+'\n')
    start=time.monotonic()
    def f(i):game(mode,b,d,i,m['seeds'][i])
    with ThreadPoolExecutor(4)as workers:
        for i,_ in enumerate(workers.map(f,range(len(m['seeds']))),1):
            if i%4==0:print(mode,i,round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:run(mode,b,src if mode=='play'else Path(sys.argv[3]).resolve())
