"""Offline environment. Keep the baseline and all public queries for each start."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import sys,runpy,gzip,json,subprocess,secrets,time
here=Path(__file__).resolve().parent
base=runpy.run_path(str(here.parent/'return_path'/'panel.py'))
src=here/'blind'
N=192
reg='research/exit_fibers/blind/draw.json'
def git(*args):
    return subprocess.check_output(['git',*args],cwd=here.parents[1])
def check(m):
    s=m['seeds']
    assert len(s)==len(set(s))==N
    for k in range(0,N,64):base['old'].prev.disjoint(s[k:k+64],m['freeze'])
    for f in [*here.parent.glob('*/blind/draw.json'),here.parent/'stream_cost/confirm/draw.json']:
        if src!=f.parent:assert set(s).isdisjoint(map(str,json.loads(f.read_bytes()).get('seeds',[]))),f
def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest()for k in ('digkiwi-play',)}
def draw(b):
    assert not src.exists()and not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(b),
           seeds=[str(secrets.randbits(64))for _ in range(N)])
    check(m)
    src.mkdir()
    (src/'draw.json').write_text(json.dumps(m,indent=2)+'\n')

def eligible(row):
    o=row['observation']
    return (row['decision']['action']=='play' and o['hold'] and o['remaining']>=10
            and 3<=o['garbage_rows']<=5 and o['locked']+o['garbage_rows']+3<=240)
def analyze(rows):
    obs=[r['observation']for r in rows if eligible(r)]
    return json.loads(subprocess.check_output(['node',here/'evaluate.mjs'],input=json.dumps(obs).encode()))

def game(b,i,seed,mode):
    w=src/f'{i:02d}.jsonl.gz'
    a=src/f'{i:02d}.json.gz'
    if mode=='audit':buf=gzip.decompress(w.read_bytes())
    else:buf=subprocess.check_output([b/'digkiwi-play','--strategy','wide','--seed',seed,'--limit','240','--trace'])
    *rows,end=map(json.loads,buf.splitlines())
    assert end['seed']==seed and end['strategy']=='wide' and end['limit']==240
    assert end['bound'] is None and end['source']=='reject'
    data=analyze(rows)
    if mode=='play':
        base['dump'](w,buf)
        base['dump'](a,data)
    if mode in ('repeat','audit'):
        other=list(map(json.loads,gzip.decompress(w.read_bytes()).splitlines()))
        for v in [*rows,*other]:v.pop('wall_us',None)
        assert [*rows,end]==other
        saved=base['read'](a)
        for item in data+saved:
            item.pop('geo')
            item.pop('dp')
        assert saved==data
    return i

def play(mode,b):
    assert mode in ('audit','play','repeat')
    m=json.loads((src/'draw.json').read_bytes())
    check(m)
    if mode=='play':
        assert not git('status','--porcelain')and hashes(b)==m['binaries']
        assert git('show','HEAD:'+reg)==(src/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    start=time.monotonic()
    with ThreadPoolExecutor(4)as ex:
        futures=[ex.submit(game,b,i,seed,mode)for i,seed in enumerate(m['seeds'])]
        for n,f in enumerate(as_completed(futures),1):
            print(n,f.result(),round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:play(mode,b)
