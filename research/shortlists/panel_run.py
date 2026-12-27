"""Only the game host receives seeds. Games cannot depend on local analyses."""
from boards import *
from study_run import validate,generate
from shifted import audit
from tempfile import TemporaryDirectory
from datetime import datetime,timezone
from hashlib import sha256
import secrets
from census import census,swap,crossed
from results import stats

def check_draw(seeds,freeze):
    validate(seeds,freeze)
    for src in ['option_value/results','equal_time/blind','frontier5/blind','delay/blind','deadline_cost/blind']:
        assert set(seeds).isdisjoint(json.loads((ROOT/src/'draw.json').read_bytes())['seeds'])
    prior=json.loads((ROOT/'equal_time/results/draw.json').read_bytes())
    assert set(seeds).isdisjoint({x for c in prior['cells'] for name in ('pieces','holes') for x in c[name]})

def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest() for k in ['digkiwi-play','cover','outer']}
def draw(b,s):
    assert not subprocess.check_output(['git','status','--porcelain'])
    rev=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    seeds=[str(secrets.randbits(64)) for _ in range(64)]
    check_draw(seeds,rev)
    s.mkdir(exist_ok=True,parents=True)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,binaries=hashes(b))
    with (s/'draw.json').open('x') as f:json.dump(m,f,indent=2);f.write('\n')
def play(b,s,m,repeat=False):
    if not repeat:
        assert not subprocess.check_output(['git','status','--porcelain'])
        assert hashes(b)==m['binaries']
        assert subprocess.check_output(['git','show','HEAD:research/shortlists/blind/draw.json'])==(s/'draw.json').read_bytes()
        assert not subprocess.check_output(['git','diff','--name-only',m['freeze'],'HEAD','--','.',':!research/shortlists/blind/draw.json'])
    check_draw(m['seeds'],m['freeze'])
    def one(i):
        if repeat:
            with TemporaryDirectory(dir=b) as tmp:
                rows,end=generate(b,Path(tmp),i,m['seeds'][i])
                before,old=generate(b,s,i,m['seeds'][i])
                for r in rows+before:r.pop('wall_us',None)
                assert rows==before and end==old
        else:generate(b,s,i,m['seeds'][i])
    start=time.monotonic()
    with ThreadPoolExecutor(4) as p:
        for j,_ in enumerate(p.map(one,range(64)),1):
            if not j%8:print('games',j,time.monotonic()-start,flush=True)
def verify(b,s,d,n):
    out=json.loads(subprocess.check_output(['node',ROOT/'shortlists/replay.mjs',s,'check']))
    games=[]
    with TemporaryDirectory(dir=b) as tmp:
        for i in range(n):
            *rows,end=[json.loads(z) for z in gzip.decompress((s/f'{i:02}.jsonl.gz').read_bytes()).splitlines()]
            assert end['bound'] is None and end['strategy']=='wide' and end['source']=='reject' and end['limit']==240
            a=dict(trace=[[r['observation'],r['decision']['inputs']] for r in rows if r['decision']['action']=='play'],remaining=100-end['cleared'])
            for o,k in a['trace']:
                if k[0]=='Hold' and not o['hold']:o['hold']=o['next'][0]
            dump(Path(tmp)/f'{i:02}.json.gz',json.dumps([[0,[a]]]).encode())
            games.append(dict(i=i,**end))
        second=audit(s,Path(tmp))
        assert out['locks']==second['second_locks'] and out['shifts']==second['shifts']
        out.update(second)
    d.mkdir(exist_ok=True,parents=True)
    table(d/'games.csv',games)
    (d/'audit.json').write_text(json.dumps(out,indent=2)+'\n')
    print('verified',out,flush=True)
def analyze(b,s,d):
    verify(b,s,d,64)
    census(b,s,d,64,True)
    crossed(b,s,d,64)
    swap(b,s,d,64)
    stats(d,64)
if __name__=='__main__':
    mode=sys.argv[1]
    b,s=map(Path,sys.argv[2:4])
    if mode=='draw':draw(b,s)
    elif mode=='analyze':analyze(b,s,Path(sys.argv[4]))
    else:
        assert mode in ('play','repeat')
        play(b,s,json.loads((s/'draw.json').read_bytes()),mode=='repeat')
