"""New conditional draws for the three preselected cross-policy agreements."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import sys
from analyze import DATA, assess
from trial import cpu, call, validate

PREF = {16:'C',18:'S',23:'C'}
OFFSET = 100_000_000
FILE = DATA/'held.jsonl.gz'


def load(i):
    with gzip.open(DATA/f'batch{i//4*4}.jsonl.gz') as f:
        return json.loads(list(f)[i%4])


def run(i):
    r=load(i)
    r['request']['cross_worlds']=[14727001001+4*i+j for j in range(4)]
    r['game']=call(r['request'],limit=70)
    return r


def check(r):
    validate(r,OFFSET)
    orig=load(r['i'])['game']
    g=r['game']
    assert g['prefix']==orig['prefix']
    assert g['proposals']==orig['proposals']
    for s,c in g['proposals']:
        for j in (s,c):
            for k in ('placement','before','nodes','trace'):
                assert g['decisions'][j][k]==orig['decisions'][j][k]


if __name__=='__main__':
    if sys.argv[1:]==['run']:
        start=cpu()
        with ThreadPoolExecutor(3) as pool:
            rows=list(pool.map(run,PREF))
        print('CPU',cpu()-start)
        for r in rows:
            check(r)
        with gzip.open(FILE,'wt') as f:
            for r in rows:
                print(json.dumps(r),file=f)
    else:
        with gzip.open(FILE) as f:
            rows=list(map(json.loads,f))
        assert [r['i'] for r in rows]==list(PREF)
        for r in rows:
            check(r)
        results=assess(rows)['per_source']
        for p in results:
            pref=PREF[p['i']]
            a=1 if pref=='C' else -1
            p['preferred']=pref
            p['preferred_minus_alternative']=[a*p['mean'][k] for k in ('under_S','under_C')]
        print(json.dumps(results,indent=2))
