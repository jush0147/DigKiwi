"""Prospective measurement of structural differences. No interventions."""
import sys, json, gzip, secrets, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from datetime import datetime, timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fast_release'))
import registered as prev
base=prev.base
git=base.git
N=128
reg='research/third_hole/blind/draw.json'
s=HERE/'blind'

def check(seeds,rev):
    assert len(seeds)==len(set(seeds))==N
    for j in range(0,N,64):
        prev.disjoint(seeds[j:j+64],rev)
    for f in HERE.parent.glob('*/blind/draw.json'):
        if HERE not in f.parents:
            assert set(seeds).isdisjoint(json.loads(f.read_bytes()).get('seeds',[])),f

def digest(seeds):
    return sha256(('\n'.join(seeds)+'\n').encode()).hexdigest()

def executable(b):
    return sha256((b/'digkiwi-play').read_bytes()).hexdigest()

def draw(b):
    assert not git('status','--porcelain') and not s.exists()
    rev=git('rev-parse','HEAD').decode().strip()
    assert executable(b)==json.loads((HERE.parent/'exit_map/blind/draw.json').read_bytes())['binaries']['digkiwi-play']
    seeds=[str(secrets.randbits(64))for _ in range(N)]
    check(seeds,rev)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,
           seed_sha256=digest(seeds),binary=executable(b))
    s.mkdir()
    with (s/'draw.json').open('x') as f:
        json.dump(m,f,indent=2)
        f.write('\n')

def run(mode,b,d):
    assert mode in ['play','audit','repeat']
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        assert not git('status','--porcelain') and executable(b)==m['binary']
        assert git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    seeds=m['seeds']
    check(seeds,m['freeze'])
    assert digest(seeds)==m['seed_sha256']
    d.mkdir(exist_ok=True,parents=True)
    if mode=='repeat':
        assert not list(d.glob('*.jsonl.gz'))
        (d/'draw.json').write_bytes((s/'draw.json').read_bytes())
    def one(i):
        if mode=='repeat':
            a,x=base.generate(b,d,i,seeds[i])
            z,y=base.generate(b,s,i,seeds[i])
            for r in a+z:r.pop('wall_us',None)
            assert (a,x)==(z,y)
        elif mode=='play':base.generate(b,s,i,seeds[i])
        else:assert (s/f'{i:02}.jsonl.gz').exists()
    start=time.monotonic()
    with ThreadPoolExecutor(4) as p:
        for j,_ in enumerate(p.map(one,range(N)),1):
            if j%16==0:print('starts',j,round(time.monotonic()-start,3),flush=True)
    base.verify(b,s,d,N)
    subprocess.run(['node',HERE.parent/'reveal_frontier/scan.mjs',s,d],check=True)
    subprocess.run(['node','--max-old-space-size=8192',HERE.parent/'essential_moves/menu.mjs',d,d,'play' if mode=='play' else 'audit'],check=True)
    subprocess.run(['node','--max-old-space-size=8192',HERE/'scan.mjs',d,d],check=True)
    if mode!='play':
        assert gzip.decompress((s/'values.gz').read_bytes())==gzip.decompress((d/'values.gz').read_bytes())
        assert gzip.decompress((s/'menus.gz').read_bytes())==gzip.decompress((d/'menus.gz').read_bytes())
        assert gzip.decompress((s/'queries.gz').read_bytes())==gzip.decompress((d/'queries.gz').read_bytes())
        subprocess.run(['node',HERE.parent/'reveal_frontier/audit.mjs',d],check=True)
        for f in ['games.csv','audit.json']:
            assert (s/f).read_bytes()==(d/f).read_bytes(),f

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:run(mode,b,s if mode=='play' else Path(sys.argv[3]).resolve())
