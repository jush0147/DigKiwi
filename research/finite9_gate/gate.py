from pathlib import Path
import gzip,json,sys,subprocess,resource
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
DATA=HERE/'data'
ROOT=HERE.parents[1]
OLD=HERE.parent/'finite9_access/data'


def load(path):
    with gzip.open(path) as f:
        return [json.loads(x) for x in f]


def call(req):
    p=subprocess.run(['prlimit','--cpu=90:91','--',ROOT/'target/release/examples/full_cheese','--projection'],
                     cwd=ROOT,text=True,input=json.dumps(req),capture_output=True,timeout=200)
    assert p.returncode==0,(req['seed'],p.stderr)
    return json.loads(p.stdout)


def proposal(g):
    req=dict(seed=g['seed'],stage=g['stage'],arm='screen',finite_only=True,
             roll=[t['inputs'] for t in g['roll']])
    trace=call(dict(req,world=14117001001+g['i'],gate=True))
    assert trace['keys']==g['arms'][0]['finite'][0]['inputs']
    choices=dict(base=trace['keys'])
    valid=[r for r in trace['rows'] if r['inputs'] and r['id']!=trace['winner'] and r['rank'] is not None]
    inside=sorted((r for r in valid if r['scores']),key=lambda r:r['rank'])
    outside=[r for r in valid if not r['scores']]
    if inside:
        choices['second']=inside[0]['inputs']
        if outside:
            choices['cut']=outside[0]['inputs']
    return dict(i=g['i'],req=req,trace=trace,choices=choices)


def run():
    games=sum([load(OLD/f'batch{i}.jsonl.gz') for i in range(0,16,4)],[])
    with ThreadPoolExecutor(4) as pool:
        plans=list(pool.map(proposal,games))
        (DATA/'plans.json').write_text(json.dumps(plans,indent=2))
        print([(len(p['trace']['rows']),len(p['choices'])) for p in plans],flush=True)
        for start in range(0,16,4):
            jobs=[(p,j,k) for p in plans[start:start+4] for j in range(4) for k in p['choices']]
            def worker(job):
                p,j,k=job
                i=p['i']
                r=call(dict(p['req'],world=14127001001+4*i+j,forced=p['choices'][k]))
                return dict(i=i,j=j,arm=k,**r)
            rows=list(pool.map(worker,jobs))
            cpu=sum(r['ticks'] for r in rows)/100
            print(start,len(rows),cpu,flush=True)
            with gzip.open(DATA/f'batch{start}.jsonl.gz','wt') as f:
                for r in rows:
                    print(json.dumps(r,separators=(',',':')),file=f)
            if start==0:
                assert cpu<240 and len(rows)>16
            u=resource.getrusage(resource.RUSAGE_CHILDREN)
            assert u.ru_utime+u.ru_stime<1800


if __name__=='__main__':
    run()
