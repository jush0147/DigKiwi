"""Prospective local comparison. The observer never controls the baseline."""
from trigger import R,event,Path,sys,subprocess,table,json
from paired_forks import stats,digs,identity
from panel_run import check_draw,generate,verify
from verify_forks import save
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
import secrets,time,gzip

def validate(seeds,rev):
    check_draw(seeds,rev)
    assert not set(seeds).intersection(R.SEEDS)

def hashes(b):
    return {k:sha256((b/k).read_bytes()).hexdigest() for k in ['digkiwi-play','repair-host','watch','menu','exit']}

def git(*args):
    return subprocess.check_output(['git',*args])

def draw(b,s):
    assert not git('status','--porcelain')
    rev=git('rev-parse','HEAD').decode().strip()
    seeds=[str(secrets.randbits(64)) for _ in range(64)]
    validate(seeds,rev)
    s.mkdir(exist_ok=True,parents=True)
    with (s/'draw.json').open('x') as f:
        json.dump(dict(freeze=rev,utc=datetime.now(timezone.utc).isoformat(),seeds=seeds,binaries=hashes(b)),f,indent=2)
        f.write('\n')

def branch(b,rows,seed,v):
    if not v:return []
    t=v['t']
    req=dict(seed=seed,o=rows[t]['observation'],prefix=[r['decision']['inputs']for r in rows[:t]],plans=v['plans'])
    raw=subprocess.check_output([b/'repair-host'],text=True,input=json.dumps(req)+'\n')
    return [[t,json.loads(raw)]]

def play(b,s,d,mode):
    m=json.loads((s/'draw.json').read_bytes())
    if mode=='play':
        assert not git('status','--porcelain') and hashes(b)==m['binaries']
        reg='research/continuation_cost/blind/draw.json'
        assert git('show','HEAD:'+reg)==(s/'draw.json').read_bytes()
        assert not git('diff','--name-only',m['freeze'],'HEAD','--','.',':!'+reg)
    validate(m['seeds'],m['freeze'])
    d.mkdir(exist_ok=True,parents=True)
    (d/'forks').mkdir(exist_ok=True)
    src=d if mode=='repeat' else s
    def run(i):
        seed=m['seeds'][i]
        rows,end=generate(b,src,i,seed)
        if mode=='repeat':
            baseline,ref=generate(b,s,i,seed)
            for r in rows+baseline:r.pop('wall_us',None)
            assert rows==baseline and end==ref
        v=event(b,rows)
        r=d/'forks'/f'{i:02}.json.gz'
        if mode=='audit':
            outcomes=R.read(s/'forks'/r.name)
        else:
            outcomes=branch(b,rows,seed,v)
        R.write(r,outcomes)
        return v
    start=time.monotonic()
    with ThreadPoolExecutor(4)as ex:
        events=[]
        for i,v in enumerate(ex.map(run,range(64)),1):
            events.append(v)
            if not i%8:print('starts',i,round(time.monotonic()-start,1),flush=True)
    R.write(d/'events.gz',events)
    results(b,s,d)

def results(b,s,d):
    verify(b,s,d,64)
    save(s,d,['forks'],d/'verified.json')
    outcomes=[];timings=[];games=[]
    cols=['first','rank','best']
    for i,v in enumerate(R.read(d/'events.gz')):
        *rows,end=[json.loads(z)for z in gzip.open(s/f'{i:02}.jsonl.gz')]
        won=end['status']=='finish'
        games.append((end['pieces'] if won else 241,won))
        data=R.read(d/'forks'/f'{i:02}.json.gz')
        z=dict(i=i,t=v['t'] if v else '',exits=len(v['plans']) if v else 0)
        arms=[]
        if v:
            (t,arms),=data
            assert t==v['t'] and 2<=len(arms)<=16
            o=rows[t]['observation']
            for arm,key,p in zip(arms,v['states'],v['plans'],strict=True):
                assert arm['pieces']<=t+14 and arm['trace'][0][0]==o
                assert [k for _,k in arm['trace'][:len(p)]]==p
                assert all(digs(o,arm,j)>=n for j,n in enumerate(v['due']))
                if len(arm["trace"])==len(p):
                    assert arm["status"] in ("topout","no_move")
                    continue
                assert identity(arm['trace'][len(p)][0],len(p))==key
            assert len({str(k)for k in v['states']})==len(arms)
        else:assert not data
        for h in [1,6,10,14]:
            gains=[0,0,0]
            if v:
                y=rows[t+h]['observation']['remaining'] if t+h<len(rows) else 100-end['cleared']
                base=o['remaining']-y
                deltas=[digs(o,a,h)-base for a in arms]
                gains=[deltas[v['first']],deltas[v['rank']],max(deltas)]
                timings.append(dict(i=i,horizon=h,wide=base,deltas=' '.join(map(str,deltas))))
            for k,x in zip(cols,gains):z[k+str(h)]=x
        z['failed']=sum(a['status']!='limit' for a in arms)
        outcomes.append(z)
    table(d/'per_start.csv',outcomes)
    table(d/'per_exit.csv',timings)
    from statistics import mean
    summary=dict(n=len(games),finished=sum(w for _,w in games),min=min(k for k,_ in games),
                 mean=mean(k for k,_ in games),hits={str(h):sum(k<=h for k,_ in games)for h in [156,159,165,170,175]},
                 events=sum(bool(z['exits'])for z in outcomes),exits=sum(z['exits']for z in outcomes),
                 failures=sum(z['failed']for z in outcomes))
    for arm in cols:
        for h in [1,6,10,14]:
            key=arm+str(h)
            raw=[v[key]for v in outcomes]
            summary[key]=dict(stats([(x,1)for x in raw]),wins=sum(x>0 for x in raw),losses=sum(x<0 for x in raw))
    (d/'trial.json').write_text(json.dumps(summary,indent=1)+'\n')
    print('paired local upper bound',summary['best14'])
if __name__=='__main__':
    mode=sys.argv[1];b,s=map(Path,sys.argv[2:4])
    if mode=='draw':draw(b,s)
    else:
        assert mode in ('play','repeat','audit')
        play(b,s,s if mode=='play' else Path(sys.argv[4]),mode)
