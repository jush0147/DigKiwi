"""Only the evaluation harness and simulator see the tape."""
import json,gzip,time,secrets,subprocess,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'visible_cost'))
import run_panel as old
git,save,read=old.git,old.save,old.read
N=128
src=HERE/'blind'
reg='research/exit_control/blind/draw.json'

def disjoint(seeds,rev):
    assert len(seeds)==len(set(seeds))==N
    for j in range(0,N,64):old.prev.disjoint(seeds[j:j+64],rev)
    for f in [*HERE.parent.glob('*/blind/draw.json'),HERE.parent/'stream_cost/confirm/draw.json']:
        if HERE not in f.parents:
            assert set(seeds).isdisjoint(json.loads(f.read_bytes()).get('seeds',[])),f
    assert not set(seeds).intersection(json.loads((old.s/'draw.json').read_bytes())['seeds'])

def hashes(b):
    return {f:sha256((b/f).read_bytes()).hexdigest()for f in ['digkiwi-play','exit-host']}

def draw(b):
    assert not src.exists() and not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    h=hashes(b)
    assert h['digkiwi-play']==json.loads((old.s/'draw.json').read_bytes())['hashes']['digkiwi-play']
    seeds=[str(secrets.randbits(64))for _ in range(N)]
    disjoint(seeds,rev)
    src.mkdir()
    manifest=dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,hashes=h)
    (src/'draw.json').write_text(json.dumps(manifest,indent=2)+'\n')

def inputs(rows):
    return [[r['observation'],r['decision']]for r in rows if 16<=r['observation']['remaining']<=93]

def policy(rows):
    public=inputs(rows)
    out=json.loads(subprocess.check_output(['node',HERE/'stream.mjs'],input=json.dumps(public),text=True))
    choice=out['fork']
    if choice:
        assert choice['t']==public[len(out['clocks'])-1][0]['locked']
    else:assert len(public)==len(out['clocks'])
    return choice,out['clocks']

def game(mode,b,d,i,seed):
    name=f'{i:02}'
    trace=name+'.jsonl.gz'
    result=name+'.json.gz'
    clock=name+'.clock.gz'
    if mode=='audit':raw=gzip.decompress((src/trace).read_bytes())
    else:
        if mode=='dev':raw=gzip.decompress((old.s/trace).read_bytes())
        else:raw=subprocess.check_output([b/'digkiwi-play','--strategy','wide','--seed',seed,'--limit','240','--trace'])
        save(d/trace,raw)
    *rows,fin=map(json.loads,raw.splitlines())
    assert fin['seed']==seed and fin['limit']==240 and fin['strategy']=='wide'
    assert fin['source']=='reject' and fin['bound'] is None
    fork,clocks=policy(rows)
    if mode=='audit':
        assert read(src/result)[0]==fork and len(read(src/clock))==len(clocks)
        if fork:assert policy(rows[:fork['t']+1])[0]==fork
        return
    data=None
    if fork:
        t=fork['t']
        job=dict(seed=seed,prefix=[r['decision']['inputs'] for r in rows[:t]],o=rows[t]['observation'],
                 pos=fork['good'],neg=fork['other'],book=fork['book'])
        data=json.loads(subprocess.check_output([b/'exit-host'],input=json.dumps(job)+'\n',text=True))
        for alt in data['arms']:
            assert alt['trace'][0]==[job['o'],job['pos'][0]]
        assert data['word'] in fork['pair']['W']
    save(d/result,[fork,data])
    save(d/clock,clocks)
    if mode=='repeat':
        assert read(src/result)==[fork,data]
        expected=list(map(json.loads,gzip.decompress((src/trace).read_bytes()).splitlines()))
        for r in [*rows,fin,*expected]:r.pop('wall_us',None)
        assert expected==[*rows,fin]
    if mode=='dev':print(name,fork and fork['pair']['D'],fin['pieces'],data and [a['pieces']for a in data['arms']],flush=True)

def run(mode,b,d):
    assert mode in ['dev','play','repeat','audit']
    if mode=='dev':
        m=json.loads((old.s/'draw.json').read_bytes())
        m['seeds']=m['seeds'][:12]
    else:
        m=json.loads((src/'draw.json').read_bytes())
        disjoint(m['seeds'],m['freeze'])
    if mode=='play':
        assert not git('status','--porcelain') and hashes(b)==m['hashes']
        assert git('show','HEAD:'+reg)==(src/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    if mode in ('dev','repeat'):
        d.mkdir(parents=True)
        (d/'draw.json').write_text(json.dumps(m,indent=2)+'\n')
    start=time.monotonic()
    def one(i):game(mode,b,d,i,m['seeds'][i])
    with ThreadPoolExecutor(4)as ex:
        for i,_ in enumerate(ex.map(one,range(len(m['seeds']))),1):
            if i%4==0:print(mode,i,round(time.monotonic()-start,2),flush=True)

if __name__=='__main__':
    mode=sys.argv[1]
    b=Path(sys.argv[2]).resolve()
    if mode=='draw':draw(b)
    else:run(mode,b,src if mode in ('play','audit')else Path(sys.argv[3]).resolve())
