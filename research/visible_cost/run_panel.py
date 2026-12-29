"""Score public choices, then check realized transitions and fork once."""
import gzip,json,secrets,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fast_release'))
import registered as prev
git=prev.base.git
N=64
s=HERE/'blind'
reg='research/visible_cost/blind/draw.json'

def check(seeds,rev):
    assert len(seeds)==len(set(seeds))==N
    prev.disjoint(seeds,rev)
    for f in [*HERE.parent.glob('*/blind/draw.json'),HERE.parent/'stream_cost/confirm/draw.json']:
        if HERE not in f.parents:
            assert set(seeds).isdisjoint(json.loads(f.read_bytes()).get('seeds',[])),f

def hashes(b):
    return {p:sha256((b/p).read_bytes()).hexdigest() for p in ['digkiwi-play','reroute-host','offer-host','price']}

def draw(b):
    assert not git('status','--porcelain') and not s.exists()
    rev=git('rev-parse','HEAD').decode().strip()
    digests=hashes(b)
    assert digests['digkiwi-play']==json.loads((HERE.parent/'lazy_certificates/blind/draw.json').read_bytes())['binary']
    seeds=[str(secrets.randbits(64))for _ in range(N)]
    check(seeds,rev)
    m=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,hashes=digests)
    s.mkdir()
    (s/'draw.json').write_text(json.dumps(m,indent=2)+'\n')

def window(rows):
    goal=None
    for r in rows:
        o=r['observation']
        if goal is None:
            if o['locked']<28 or not o['hold'] or o['remaining']<36 or o['garbage_rows']!=9:continue
            goal=o['remaining']-6
        if o['remaining']==goal:break
        if r['decision']['action']!='play':break
        yield o,o['remaining']-goal,r['decision']

def score(b,rows):
    jobs=list(window(rows))
    if not jobs:return [],[],None
    start=time.perf_counter()
    offers=[json.loads(r) for r in subprocess.check_output([b/'offer-host'],
        input=''.join(json.dumps(o)+'\n' for o,_,_ in jobs),text=True).splitlines()]
    mid=time.perf_counter()
    inputs=[dict(o=o,count=c,players=[w,*a])for (o,c,w),a in zip(jobs,offers,strict=True)]
    output=[json.loads(r) for r in subprocess.check_output(['node',HERE/'actions.mjs',b/'price'],
        input=json.dumps(inputs),text=True).splitlines()]
    end=time.perf_counter()
    choice=None
    log=[]
    for j,(job,out) in enumerate(zip(inputs,output,strict=True)):
        t=job['o']['locked']
        v=out['v']
        if v['pick'] and choice is None:
            choice=dict(t=t,keys=v['keys'],pick=v['pick'])
        assert sum(1<<'IOTSZJL'.index(x) for x in v['pool'])==rows[t]['mask']
        for _,before,*post in v['costs']:assert min(post)>=before>=v['root']
        x=None
        if t+1<len(rows):
            nxt=rows[t+1]['observation']
            x=nxt['next'][-1]
            post=v['costs'][v['indices'][0]][2+v['pool'].index(x)]
            if j+1<len(output):
                assert post==1+output[j+1]['v']['root'],(j,t,post,output[j+1]['v']['root'])
            elif nxt['remaining']==job['o']['remaining']-job['count']:assert post==1
        log.append(dict(t=t,count=job['count'],offers=offers[j],v=v,x=x))
    return log,dict(offers_ms=1000*(mid-start),actions_ms=1000*(end-mid),
                    clocks=[out['clock']for out in output]),choice

def save(path,obj):
    data=obj if isinstance(obj,bytes) else json.dumps(obj,separators=(',',':')).encode()
    with path.open('xb') as f:f.write(gzip.compress(data,mtime=0))

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def game(mode,b,d,i,seed):
    name=f'{i:02}'
    trace=name+'.jsonl.gz'
    if mode in ('play','repeat'):
        raw=subprocess.check_output([b/'digkiwi-play','--strategy','wide','--seed',seed,'--limit','240','--trace'])
        save(d/trace,raw)
    else:raw=gzip.decompress((d/trace).read_bytes())
    *rows,fin=map(json.loads,raw.splitlines())
    assert fin['seed']==seed and fin['strategy']=='wide' and fin['source']=='reject'
    assert fin['bound'] is None and fin['limit']==240
    log,timing,choice=score(b,rows)
    if mode=='audit':
        assert read(d/(name+'.panel.gz'))==log and read(d/(name+'.json.gz'))[0]==choice
        return
    alt=None
    if choice:
        t=choice['t']
        job=dict(seed=seed,prefix=[r['decision']['inputs'] for r in rows[:t]],
                 o=rows[t]['observation'],keys=choice['keys'])
        alt=json.loads(subprocess.check_output([b/'reroute-host'],input=json.dumps(job)+'\n',text=True))
        assert alt['trace'][0]==[job['o'],choice['keys']]
    save(d/(name+'.panel.gz'),log)
    save(d/(name+'.json.gz'),[choice,alt])
    save(d/(name+'.clock.gz'),timing)
    if mode=='repeat':
        for ext in ['.panel.gz','.json.gz']:assert read(d/(name+ext))==read(s/(name+ext))
        expected=list(map(json.loads,gzip.decompress((s/trace).read_bytes()).splitlines()))
        for r in [*rows,fin,*expected]:r.pop('wall_us',None)
        assert expected==[*rows,fin]
    if mode=='dev':print(name,len(log),choice,fin['pieces'],alt and alt['pieces'],flush=True)

def run(mode,b,d):
    assert mode in ['play','audit','repeat','dev']
    if mode=='dev':
        d.mkdir(exist_ok=True,parents=True)
        src=HERE.parent/'stream_cost/confirm/same'
        seeds=json.loads((src/'draw.json').read_bytes())['seeds'][:8]
        for i in range(len(seeds)):
            f=f'{i:02}.jsonl.gz'
            (d/f).write_bytes((src/f).read_bytes())
    else:
        m=json.loads((s/'draw.json').read_bytes())
        seeds=m['seeds']
        check(seeds,m['freeze'])
        if mode=='play':
            assert not git('status','--porcelain') and hashes(b)==m['hashes']
            assert git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
            assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
        if mode=='repeat':
            d.mkdir(parents=True)
            (d/'draw.json').write_bytes((s/'draw.json').read_bytes())
    start=time.monotonic()
    def one(i):game(mode,b,d,i,seeds[i])
    with ThreadPoolExecutor(4) as pool:
        for i,_ in enumerate(pool.map(one,range(len(seeds))),1):
            if not i%4:print(mode,i,round(time.monotonic()-start,1),flush=True)

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:run(mode,b,s if mode in ('play','audit') else Path(sys.argv[3]).resolve())
