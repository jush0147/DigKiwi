"""The game host supplies a public prefix, then plays all relevant arms."""
from public10 import *
import trial7
from choice7 import first
from study_run import validate,generate
import time,secrets
from hashlib import sha256
from datetime import datetime,timezone

def hashes(build):
    return dict(trial7.hashes(build),ten=sha256((build/'ten').read_bytes()).hexdigest())

def register(build,dst):
    assert not subprocess.check_output(['git','status','--porcelain'])
    freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    seeds=[str(secrets.randbits(64)) for _ in range(64)]
    validate(seeds,freeze)
    for src in ['option_value/results','equal_time/blind','frontier5/blind','delay/blind']:
        assert set(seeds).isdisjoint(json.loads((ROOT/src/'draw.json').read_bytes())['seeds'])
    prior=json.loads((ROOT/'equal_time/results/draw.json').read_bytes())
    assert set(seeds).isdisjoint({x for c in prior['cells'] for name in ('pieces','holes') for x in c[name]})
    m=dict(seeds=seeds,freeze=freeze,utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(build))
    dst.mkdir(exist_ok=True,parents=True)
    with (dst/'draw.json').open('x') as f:json.dump(m,f,indent=2);f.write('\n')

def budgeted(o,c,build):
    q=quick(o,c,build)
    for a in ('wide','single'):del q[a]['cpu']
    return q

def forecast(o,c,build,full=False):
    if o['garbage_rows']<7:return None
    a,b=c['wide'],c['move']
    task=packet(o,7,choices=[a,b])
    fast=budgeted(o,c,build)
    r,=parse10(compute(build,[task],['full'] if full else []))
    assert len(suffix(pool(o)))==r.count
    w,g=[scores(r,move) for move in (a,b)]
    assert fast['wide']['stop'] or fast['wide']['covered']==w[1]
    assert fast['single']['covered']<=g[0] and (fast['single']['stop'] or fast['single']['covered']==g[0])
    assert not fast['use'] or g[0]>w[1]
    return dict(fast=fast,worlds=r.count,wide=w,single=g,select=int(g[0]>w[1]))

def predict(rows,build):
    tape=[dict(observation=r['observation'],decision=r['decision']) for r in rows]
    c=first(tape,build)
    return c,forecast(tape[c['t']]['observation'],c,build) if c else None

def run(build,dst,seeds):
    def one(i):
        rows,end=generate(build,dst,i,seeds[i])
        path=dst/f'{i:02}.json.gz'
        if path.exists():return
        c,fc=predict(rows,build)
        # The original Single and Guard plans are produced independently.
        result=trial7.evaluate(seeds[i],rows,build)
        assert (result and result['first'])==c
        if result:result['forecast']=fc
        dump(path,(json.dumps(result,separators=(',',':'))+'\n').encode())
    start=time.monotonic()
    with ThreadPoolExecutor(4) as p:
        for i,_ in enumerate(p.map(one,range(len(seeds))),1):
            if i%8==0:print(i,round(time.monotonic()-start,1),flush=True)

if __name__=='__main__':
    cmd,b,path=sys.argv[1:]
    build,dst=Path(b),Path(path)
    if cmd=='draw':register(build,dst)
    else:
        assert cmd in ('run','repeat')
        m=json.loads((dst/'draw.json').read_bytes())
        if cmd=='run':
            assert m['binaries']==hashes(build)
            assert subprocess.check_output(['git','show','HEAD:research/deadline_cost/blind/draw.json'])==(dst/'draw.json').read_bytes()
            assert not subprocess.check_output(['git','diff','--name-only',m['freeze'],'HEAD','--','.',':!research/deadline_cost/blind'])
        validate(m['seeds'],m['freeze'])
        run(build,dst,m['seeds'])
