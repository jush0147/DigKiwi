"""32 independent 2 by 2 blocks, 64 natural and 64 exchanged games."""
import gzip,json,os,secrets,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from tapes import read

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fast_release'))
import registered as prev
base=prev.base
git=base.git
N=64
s=HERE/'confirm'
reg='research/stream_cost/confirm/draw.json'

def check(seeds,rev):
    assert len(seeds)==len(set(seeds))==N
    prev.disjoint(seeds,rev)
    assert set(seeds).isdisjoint(json.loads((HERE/"blind/draw.json").read_bytes())["seeds"])
    for f in HERE.parent.glob('*/blind/draw.json'):
        if HERE not in f.parents:
            assert set(seeds).isdisjoint(json.loads(f.read_bytes()).get('seeds',[])),f

def hashes(b):
    return {p:sha256((b/p).read_bytes()).hexdigest() for p in ['digkiwi-play','cross','stream']}

def draw(b):
    assert not git('status','--porcelain') and not s.exists()
    rev=git('rev-parse','HEAD').decode().strip()
    digests=hashes(b)
    assert digests['digkiwi-play']==json.loads((HERE.parent/'lazy_certificates/blind/draw.json').read_bytes())['binary']
    seeds=[str(secrets.randbits(64))for _ in range(N)]
    check(seeds,rev)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,
           order='pairs (2i,2i+1), same=(j,j), swap=(j,j xor 1), piece index first',hashes=digests)
    s.mkdir()
    (s/'draw.json').write_text(json.dumps(m,indent=2)+'\n')

def game(b,d,i,seeds,arm):
    path=d/arm/f'{i:02}.jsonl.gz'
    p=seeds[i]
    h=seeds[i^(arm=='swap')]
    exe='digkiwi-play' if arm=='same' else 'cross'
    if not path.exists():
        raw=subprocess.check_output([b/exe,'--strategy','wide','--seed',p,'--limit','240','--trace'],
                                    env=dict(os.environ,SECOND_STREAM=h))
        with path.open('xb') as out:out.write(gzip.compress(raw,mtime=0))
    raw=gzip.decompress(path.read_bytes())
    end=json.loads(raw.splitlines()[-1])
    assert end['seed']==p and end['strategy']=='wide' and end['bound'] is None
    assert end['source']=='reject' and end['status'] in {'finish','limit','no_move','topout'} and end['limit']==240
    if d!=s:
        def stripped(file):
            a=[json.loads(l)for l in gzip.open(file)]
            for z in a:z.pop('wall_us',None)
            return a
        assert stripped(path)==stripped(s/arm/path.name)
    return end

def run(mode,b,d):
    assert mode in ['play','audit','repeat']
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        assert not git('status','--porcelain') and hashes(b)==m['hashes']
        assert git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    seeds=m['seeds']
    check(seeds,m['freeze'])
    start=time.monotonic()
    for arm in ('same','swap'):
        (d/arm).mkdir(exist_ok=True,parents=True)
        (d/arm/'draw.json').write_bytes((s/'draw.json').read_bytes())
    def one(j):
        arm=['same','swap'][j%2]
        return game(b,d,j//2,seeds,arm)
    if mode!='audit':
        with ThreadPoolExecutor(4) as p:
            for j,_ in enumerate(p.map(one,range(2*N)),1):
                if j%8==0:print('games',j,round(time.monotonic()-start,2),flush=True)
    for arm in ('same','swap'):
        src=(s if mode=='audit' else d)/arm
        assert (src/'draw.json').read_bytes()==(s/'draw.json').read_bytes()
        base.verify(b,src,d/arm,N)
        if mode!='play':
            for f in ['games.csv','audit.json']:
                assert (d/arm/f).read_bytes()==(s/arm/f).read_bytes()
    print('verified both arms',round(time.monotonic()-start,2),flush=True)

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:run(mode,b,s if mode=='play' else Path(sys.argv[3]).resolve())
