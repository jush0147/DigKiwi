"""Generate only V2 Wide games, then evaluate fixed public queries offline."""
from release import *
from compare_forks import validate,git
from panel_run import generate,verify
from datetime import datetime,timezone
import secrets
from hashlib import sha256

def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest() for k in ['digkiwi-play','watch','menu','exit','hold_open']}

def disjoint(seeds,freeze):
    validate(seeds,freeze)
    assert not set(seeds).intersection(json.loads((PREV/'blind/draw.json').read_bytes())['seeds'])

def draw(b,s):
    assert not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    seeds=[str(secrets.randbits(64))for _ in range(64)]
    disjoint(seeds,rev)
    s.mkdir(exist_ok=True,parents=True)
    with (s/'draw.json').open('x')as f:
        json.dump(dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,binaries=hashes(b)),f,indent=2)
        f.write('\n')

def play(b,s,d,mode):
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        assert not git('status','--porcelain')and hashes(b)==m['binaries']
        path='research/entry_debt/blind/draw.json'
        assert git('show','HEAD:'+path)==(s/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+path)
    disjoint(m['seeds'],m['freeze'])
    d.mkdir(parents=True,exist_ok=True)
    def run(i):
        seed=m['seeds'][i]
        if mode=='repeat':
            a,x=generate(b,d,i,seed)
            old,y=generate(b,s,i,seed)
            for v in a+old:v.pop('wall_us',None)
            assert a==old and x==y
        elif mode=='play':generate(b,s,i,seed)
        else:assert (s/f'{i:02}.jsonl.gz').exists()
    start=time.monotonic()
    with ThreadPoolExecutor(4)as ex:
        for i,z in enumerate(ex.map(run,range(64)),1):
            if i%8==0:print('starts',i,round(time.monotonic()-start,2),flush=True)
    verify(b,s,d,64)
    analyze(b,s,d,True)

if __name__=='__main__':
    mode=sys.argv[1]
    b,s=map(Path,sys.argv[2:4])
    if mode=='draw':draw(b,s)
    else:
        assert mode in ('play','repeat','audit')
        play(b,s,s if mode=='play' else Path(sys.argv[4]),mode)
