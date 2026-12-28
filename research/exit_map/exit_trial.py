"""Archived full starts, first public intervention, shared-tape suffixes."""
import sys, json, gzip, secrets, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'fast_release'))
import registered as prev
from verify_forks import save
git = prev.base.git
N = 128
reg = 'research/exit_map/blind/draw.json'

def hashes(b):
    return {k: sha256((b/k).read_bytes()).hexdigest() for k in ['digkiwi-play','nine-host']}

def check(seeds, rev):
    assert len(seeds)==len(set(seeds))==N
    for j in range(0,N,64):
        prev.disjoint(seeds[j:j+64], rev)
    for name in HERE.parent.glob('*/blind/draw.json'):
        if HERE not in name.parents:
            assert set(seeds).isdisjoint(json.loads(name.read_bytes()).get('seeds',[])),name

def digest(seeds):
    return sha256(('\n'.join(seeds)+'\n').encode()).hexdigest()

def draw(b,s):
    assert not git('status','--porcelain') and not s.exists()
    rev=git('rev-parse','HEAD').decode().strip()
    seeds=[str(secrets.randbits(64)) for _ in range(N)]
    check(seeds,rev)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,
           seed_sha256=digest(seeds),binaries=hashes(b))
    s.mkdir()
    with (s/'draw.json').open('x') as f:
        json.dump(m,f,indent=2)
        f.write('\n')

def forks(b,s,d,seeds,mode):
    events={v['i']:v for v in map(json.loads,gzip.open(d/'survey.gz')) if v.get('keys')}
    (d/'forks').mkdir(exist_ok=True)
    def one(i):
        name=f'{i:02}.json.gz'
        v=events.get(i)
        if mode=='audit':
            data=prev.R.read(s/'forks'/name)
        elif v:
            t=v['t']
            rows=prev.tape(s,i)
            job=dict(seed=seeds[i],o=rows[t]['observation'],policy={'0':v['keys']},
                     prefix=[r['decision']['inputs'] for r in rows[:t]])
            arm=json.loads(subprocess.check_output([b/'nine-host'],input=json.dumps(job)+'\n',text=True))
            data=[[t,[arm]]]
        else:
            data=[]
        if v:
            (t,(arm,)),=data
            assert t==v['t'] and arm['used']==1 and arm['trace'][0][1]==v['keys']
        else:
            assert not data
        if mode=='repeat':assert data==prev.R.read(s/'forks'/name)
        prev.R.write(d/'forks'/name,data)
    with ThreadPoolExecutor(4) as p:list(p.map(one,range(len(seeds))))
    save(s,d,['forks'],d/'fork_audit.json')

def run(mode,b,s,d):
    assert mode in ['play','audit','repeat']
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        assert not git('status','--porcelain') and hashes(b)==m['binaries']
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
            a,x=prev.base.generate(b,d,i,seeds[i])
            z,y=prev.base.generate(b,s,i,seeds[i])
            for r in a+z:r.pop('wall_us',None)
            assert (a,x)==(z,y)
        elif mode=='play':prev.base.generate(b,s,i,seeds[i])
        else:assert (s/f'{i:02}.jsonl.gz').exists()
    start=time.monotonic()
    with ThreadPoolExecutor(4) as p:
        for j,_ in enumerate(p.map(one,range(N)),1):
            if j%16==0:print('starts',j,round(time.monotonic()-start,3),flush=True)
    prev.base.verify(b,s,d,N)
    subprocess.run(['node',HERE/'survey.mjs',s,d,str(N)],check=True)
    if mode!='play':
        assert gzip.decompress((s/'survey.gz').read_bytes())==gzip.decompress((d/'survey.gz').read_bytes())
    forks(b,s,d,seeds,mode)

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    s=HERE/'blind'
    if mode=='draw':draw(b,s)
    else:run(mode,b,s,s if mode=='play' else Path(sys.argv[3]).resolve())
