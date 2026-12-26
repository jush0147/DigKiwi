"""Offline host. Keep the stream out of choice7."""
from choice7 import *
from study_run import validate,generate
from datetime import datetime,timezone
from hashlib import sha256
import secrets,time

def hashes(build):
    return {n:sha256((build/n).read_bytes()).hexdigest() for n in ('action','digkiwi-play','delay-host')}

def register_trial(build,dst):
    assert not subprocess.check_output(['git','status','--porcelain'])
    freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    seeds=[str(secrets.randbits(64)) for _ in range(64)]
    validate(seeds,freeze)
    for src in ['option_value/results','equal_time/blind','frontier5/blind']:
        assert set(seeds).isdisjoint(json.loads((ROOT/src/'draw.json').read_bytes())['seeds'])
    prior=json.loads((ROOT/'equal_time/results/draw.json').read_bytes())
    assert set(seeds).isdisjoint({x for c in prior['cells'] for name in ('pieces','holes') for x in c[name]})
    m=dict(seeds=seeds,freeze=freeze,utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(build))
    dst.mkdir(exist_ok=True,parents=True)
    with (dst/'draw.json').open('x') as f:json.dump(m,f,indent=2);f.write('\n')

def evaluate(seed,rows,build):
    tape=[dict(observation=r['observation'],decision=r['decision']) for r in rows]
    c=first(tape,build)
    if not c:return None
    t=c['t']
    prefix=[r['decision']['inputs'] for r in rows[:t]]
    root=tape[t]['observation']
    def host(**job):
        return json.loads(subprocess.check_output([build/'delay-host'],text=True,
                input=json.dumps(dict(seed=seed,**job))+'\n'))
    plan=[c['keys']]
    single=host(prefix=prefix,o=root,plan=plan)
    logs=[]
    # Environment reveals a new public observation only after the last
    # action is fixed. Keep Wide whenever its landing remains feasible.
    while len(plan)<7:
        o,d=host(prefix=prefix+plan,query=True)
        if root['remaining']-o['remaining']>=5:break
        move=guard(c,root,o,d,build)
        logs.append([d,move])
        plan.append(move['keys'])
    kept=host(prefix=prefix,o=root,plan=plan) if any(m['changed'] for d,m in logs) else None
    return dict(first=c,logs=logs,single=single,kept=kept)

def run_games(build,dst,m):
    def one(i):
        seed=m['seeds'][i]
        rows,end=generate(build,dst,i,seed)
        path=dst/f'{i:02}.json.gz'
        if path.exists():return
        result=evaluate(seed,rows,build)
        dump(path,(json.dumps(result,separators=(',',':'))+'\n').encode())
    start=time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        for j,_ in enumerate(pool.map(one,range(len(m['seeds'])))):
            if j%8==7:print(j+1,'at',round(time.monotonic()-start,2),flush=True)

if __name__=='__main__':
    cmd,b,path=sys.argv[1:]
    build,dst=Path(b),Path(path)
    if cmd=='draw':register_trial(build,dst)
    elif cmd=='smoke':
        dst.mkdir(exist_ok=True)
        seeds=json.loads((OLD/'draw.json').read_bytes())['seeds'][:5]
        (dst/'draw.json').write_text(json.dumps(dict(seeds=seeds)))
        for i in range(len(seeds)):(dst/f'{i:02}.jsonl.gz').write_bytes((OLD/f'{i:02}.jsonl.gz').read_bytes())
        run_games(build,dst,dict(seeds=seeds))
    else:
        assert cmd in ('run','repeat')
        m=json.loads((dst/'draw.json').read_bytes())
        if cmd=='run':
            assert m['binaries']==hashes(build)
            assert subprocess.check_output(['git','show','HEAD:research/delay/blind/draw.json'])==(dst/'draw.json').read_bytes()
            assert not subprocess.check_output(['git','diff','--name-only',m['freeze'],'HEAD','--','.',':!research/delay/blind'])
        validate(m['seeds'],m['freeze'])
        run_games(build,dst,m)
