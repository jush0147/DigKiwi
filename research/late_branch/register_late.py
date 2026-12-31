"""Offline environment. Keep the baseline and the causal fork for each start."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import sys,runpy,gzip,json,subprocess,secrets,time
here=Path(__file__).resolve().parent
base=runpy.run_path(str(here.parent/'return_path'/'panel.py'))
src=here/'blind'
N=64
reg='research/late_branch/blind/draw.json'
def git(*args):
    return subprocess.check_output(['git',*args],cwd=here.parents[1])
def check(m):
    s=m['seeds']
    assert len(s)==len(set(s))==N
    base['old'].prev.disjoint(s,m['freeze'])
    for f in [*here.parent.glob('*/blind/draw.json'),here.parent/'stream_cost/confirm/draw.json']:
        if src!=f.parent:assert set(s).isdisjoint(map(str,json.loads(f.read_bytes()).get('seeds',[]))),f
def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest()for k in ('digkiwi-play','late-host')}
def draw(b):
    assert not src.exists()and not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(b),
           seeds=[str(secrets.randbits(64))for _ in range(N)])
    check(m)
    src.mkdir()
    (src/'draw.json').write_text(json.dumps(m,indent=2)+'\n')

def analyze(buf):
    return json.loads(subprocess.check_output(['node',here/'analyze.mjs'],input=buf))

def game(b,s,i,seed,mode):
    w=s/f'{i:02d}.jsonl.gz'
    a=s/f'{i:02d}.json.gz'
    if mode=='dev':buf=gzip.decompress(w.read_bytes())
    else:buf=subprocess.check_output([b/'digkiwi-play','--strategy','wide','--seed',seed,'--limit','240','--trace'])
    *rows,end=map(json.loads,buf.splitlines())
    assert end['seed']==seed and end['strategy']=='wide' and end['limit']==240
    assert end['bound'] is None and end['source']=='reject'
    data=analyze(buf)
    f=data['first']
    if f:
        t=f['t']
        job=dict(seed=seed,prefix=[v['decision']['inputs'] for v in rows[:t]],o=rows[t]['observation'],keys=f['keys'])
        fork=json.loads(subprocess.check_output([b/'late-host'],input=(json.dumps(job)+'\n').encode()))
        data['fork']=fork
        assert fork['pieces']==len(fork['trace'])+t
        after=len(f['keys'])
        remain=fork['trace'][after][0]['remaining']if after<len(fork['trace']) else fork['remaining']
        assert remain==job['o']['remaining']-f['k']
    if mode=='play':
        base['dump'](w,buf)
        base['dump'](a,data)
    if mode in ('repeat','dev'):
        other=list(map(json.loads,gzip.decompress(w.read_bytes()).splitlines()))
        for v in [*rows,*other]:v.pop('wall_us',None)
        assert [*rows,end]==other
    if mode=='repeat':
        saved=base['read'](a)
        for v in (data,saved):v.pop('timing')
        assert saved==data
    return i

def play(mode,b):
    assert mode in ('dev','play','repeat')
    s=here.parent/'return_path'/'blind' if mode=='dev' else src
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='dev':
        return print(game(b,s,0,m['seeds'][0],mode))
    check(m)
    if mode=='play':
        assert not git('status','--porcelain')and hashes(b)==m['binaries']
        assert git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    start=time.monotonic()
    with ThreadPoolExecutor(4)as ex:
        futures=[ex.submit(game,b,s,i,seed,mode)for i,seed in enumerate(m['seeds'])]
        for n,f in enumerate(as_completed(futures),1):
            print(n,f.result(),round(time.monotonic()-start,2),flush=True)

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:play(mode,b)
