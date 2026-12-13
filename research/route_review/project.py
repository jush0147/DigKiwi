"""Paired replay. No source IDs or recorded controls enter the suffix engine."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import gzip,json,subprocess,sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATA=HERE/'data'


def load(path):
    with gzip.open(path) as f:
        return [json.loads(x) for x in f]


def jobs():
    gs=load(HERE.parent/'finite9_stack_test/data/stack.jsonl.gz')
    result=[]
    for a,b in zip(gs[::2],gs[1::2],strict=True):
        assert (a['arm'],b['arm'])==('base','expanded')
        assert a['seed']==b['seed'] and a['roll_in'][0]['before']==b['roll_in'][0]['before']
        assert a['turns'][0]['before']==b['turns'][0]['before']
        keys=[[t['inputs'] for t in g['turns']] for g in (a,b)]
        roll=[[t['inputs'] for t in g['roll_in']] for g in (a,b)]
        assert roll[0]==roll[1]
        for g,k in zip((a,b),keys):
            result.append(dict(seed=g['seed'],entry=g['turns'][0]['before'],roll=roll[0],
                               keys=k,arm=g['arm'],extra=10 if keys[0]!=keys[1] else 0))
    assert len(result)==240 and sum(j['extra']>0 for j in result)==36
    tree=load(HERE.parent/'finite9_two/data/retry_development.jsonl.gz')[0]
    assert tree['seed']==result[0]['seed']==13462831001
    # Previously verified on the live finite replay by cert_replay.
    suffix=''.join(gs[0]['turns'][i]['before']['current_and_next_five'][-1] for i in (7,8))
    k=result[0]['keys'][:6]+tree['tree'][suffix]
    assert len(k)==14
    result.extend([dict(result[0],arm='control',extra=10),
                   dict(result[0],arm='witness',keys=k,extra=10)])
    return result


def run(j):
    p=subprocess.run(['prlimit','--cpu=40:41','--',ROOT/'target/release/examples/full_cheese',
                      '--projection'],cwd=ROOT,input=json.dumps(j),capture_output=True,text=True,timeout=100)
    assert p.returncode==0,(j['seed'],j['arm'],p.stderr)
    return dict(**j,**json.loads(p.stdout))


def stripped(rows):
    return [{k:v for k,v in r.items() if k not in ('ticks','rss','turns')}|
            dict(turns=[{k:v for k,v in t.items() if k not in ('performance','search_us')}
                        for t in r['turns']]) for r in rows]


if __name__=='__main__':
    work=jobs()
    order=sorted(range(len(work)),key=lambda i:-work[i]['extra'])
    rows=[None]*len(work)
    with ThreadPoolExecutor(4) as pool:
        for batch in (order[:4],order[4:]):
            for i,r in zip(batch,pool.map(run,[work[i] for i in batch]),strict=True):
                rows[i]=r
            cpu=sum(rows[i]['ticks'] for i in batch)/100
            print(len(batch),cpu,flush=True)
            if len(batch)==4:
                assert cpu<=60
    path=DATA/'projection.jsonl.gz'
    if sys.argv[1]=='write':
        with gzip.open(path,'wt') as f:
            for r in rows:
                print(json.dumps(r,separators=(',',':')),file=f)
    else:
        assert stripped(rows)==stripped(load(path))
