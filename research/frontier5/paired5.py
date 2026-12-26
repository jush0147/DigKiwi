"""A fresh paired 100L trial after the selected-state study."""
from policy5 import *
from single import *

def hashes(build):
    return {n:sha256((build/n).read_bytes()).hexdigest() for n in ('single','schedule','digkiwi-play','reroute-host')}

def register_trial(build,dst):
    assert not subprocess.check_output(['git','status','--porcelain'])
    freeze=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    seeds=[str(secrets.randbits(64)) for _ in range(64)]
    validate(seeds,freeze)
    for src in ['option_value/results','equal_time/blind']:
        assert set(seeds).isdisjoint(json.loads((ROOT/src/'draw.json').read_bytes())['seeds'])
    prior=json.loads((ROOT/'equal_time/results/draw.json').read_bytes())
    assert set(seeds).isdisjoint({x for c in prior['cells'] for name in ('pieces','holes') for x in c[name]})
    m=dict(seeds=seeds,freeze=freeze,utc=datetime.now(timezone.utc).isoformat(),binaries=hashes(build))
    dst.mkdir(exist_ok=True,parents=True)
    with (dst/'draw.json').open('x') as f:json.dump(m,f,indent=2);f.write('\n')

def run_games(build,dst,m):
    def one(i):
        seed=m['seeds'][i]
        rows,end=generate(build,dst,i,seed)
        pair=dst/f'{i:02}.json.gz'
        if pair.exists():return
        alt=propose(history(rows),build)
        out=None
        if alt:
            t=alt['t']
            job=dict(seed=seed,prefix=[r['decision']['inputs'] for r in rows[:t]],
                     o=rows[t]['observation'],keys=alt['keys'])
            out=json.loads(subprocess.check_output([build/'reroute-host'],text=True,input=json.dumps(job)+'\n'))
        dump(pair,(json.dumps([alt,out],separators=(',',':'))+'\n').encode())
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
        run_games(build,dst,dict(seeds=json.loads((ROOT/'option_value/results/draw.json').read_bytes())['seeds'][:3]))
    else:
        assert cmd in ('run','repeat')
        m=json.loads((dst/'draw.json').read_bytes())
        if cmd=='run':
            assert m['binaries']==hashes(build)
            assert subprocess.check_output(['git','show','HEAD:research/frontier5/blind/draw.json'])==(dst/'draw.json').read_bytes()
            assert not subprocess.check_output(['git','diff','--name-only',m['freeze'],'HEAD','--','.',':!research/frontier5/blind'])
        validate(m['seeds'],m['freeze'])
        run_games(build,dst,m)
