"""Replay the seven-dig prefix, then draw crossed, paired continuations."""
from choose import *
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from datetime import datetime,timezone
import secrets,time

def source(n):
    return dict(name=n,sha256=sha256((HERE/'design'/n).read_bytes()).hexdigest())

def manifest(build,dst):
    rev=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    assert not subprocess.check_output(['git','status','--porcelain','--',str(HERE)])
    designs=json.loads((HERE/'design/plans.json').read_bytes())
    prior=json.loads((ROOT/'option_value/results/draw.json').read_bytes())
    used=set(map(int,prior['seeds']))
    for item in designs:used.update(conditions(prior['key'],item['i'])[item['ix']-1])
    def fresh():
        x=secrets.randbits(64)
        assert x not in used
        used.add(x)
        return str(x)
    pairs=[dict(i=r['i'],ix=r['ix'],pieces=[fresh() for _ in range(3)],holes=[fresh() for _ in range(3)]) for r in designs]
    out=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),
             binary=sha256((build/'equal-host').read_bytes()).hexdigest(),
             design=[source(n) for n in ['plans.json','choices.csv']],cells=pairs)
    dst.mkdir(exist_ok=True,parents=True)
    with (dst/'draw.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')

def jobs(draw):
    base=ROOT/'option_value/results'
    prior=json.loads((base/'draw.json').read_bytes())
    designs=json.loads((HERE/'design/plans.json').read_bytes())
    if draw:
        assert draw['design']==[source(n) for n in ['plans.json','choices.csv']]
        assert len(draw['cells'])==len(designs)==133
    prefixes={}
    for j,(case,d) in enumerate(zip(cases(),designs,strict=True)):
        (i,ix),t,u,k,g=case
        assert (i,ix,t,u,k)==tuple(d[key] for key in ('i','ix','t','u','k'))
        if i not in prefixes:
            tape=gzip.decompress((base/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
            prefixes[i]=[json.loads(x)['decision']['inputs'] for x in tape[:-1]]
        o=g['trace'][t][0]
        draws=[None]
        if draw:
            m=draw['cells'][j]
            assert (i,ix)==(m['i'],m['ix'])
            draws=[[int(p),int(h)] for p in m['pieces'] for h in m['holes']]
        payload=dict(seed=prior['seeds'][i],prefix=prefixes[i][:o['locked']-t],
                     old=conditions(prior['key'],i)[ix-1],initial=[x[1] for x in g['trace'][:t]],
                     o=o,plans=d['plans'],draws=draws)
        yield j,payload

def run(build,dst,draw,limit=None):
    items=list(jobs(draw))[:limit]
    dst.mkdir(exist_ok=True,parents=True)
    def work(item):
        j,job=item
        out=dst/f'{j:03}.json.gz'
        if out.exists():return j
        raw=subprocess.check_output([build/'equal-host'],input=json.dumps(job)+'\n',text=True)
        assert len(json.loads(raw))==len(job['draws'])
        dump(out,raw.encode())
        return j
    start=time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        for idx in pool.map(work,items):
            if idx%10==0 or idx==len(items)-1:
                print(idx+1,'of',len(items),'at',round(time.monotonic()-start,2),'s',flush=True)

if __name__=='__main__':
    cmd,build,dst,*rest=sys.argv[1:]
    build,dst=Path(build),Path(dst)
    if cmd=='draw':manifest(build,dst)
    elif cmd=='smoke':run(build,dst,None,10)
    else:
        assert cmd=='run'
        draw=json.loads((Path(rest[0])/'draw.json').read_bytes())
        run(build,dst,draw)
