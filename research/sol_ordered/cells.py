"""Diagnostic only. Duplicate every fine-world query, alternating the fast arm."""
from analyze import *
import os
from concurrent.futures import ThreadPoolExecutor


def decision(trace):
    t=stable(trace)
    for c in t['calls']:
        # The paired diagnostic runs both evaluations, so raw work counters
        # in this phase now cover two copies; branch flags must still match.
        del c['profile']['phases']
    return t


def paired(i):
    d=values('val',i)
    ref=d['runs'][0]['trace'][0]
    path=DATA/f'cells{i}.json.gz'
    if '--check' in sys.argv:
        pair=json.load(gzip.open(path))
    else:
        c=subprocess.run(['taskset','-c',str(1+(i-1)%3),BIN.with_name('sol_ordered_cells'),
                          str(d['seed']),str(len(d['prefix'])),'1','A'],
                         cwd=REPO,text=True,capture_output=True,check=True,
                         env=dict(os.environ,SOL_TIMING_PHASE=str(i%2)))
        rows=[list(map(int,s.split()[1:])) for s in c.stderr.splitlines() if s.startswith('cell ')]
        pair=dict(trace=json.loads(c.stdout),rows=rows)
    trace=pair['trace']
    audit(trace)
    assert trace['prefix']==d['prefix'] and decision(trace['runs'][0]['trace'][0])==decision(ref)
    assert trace['runs'][0]['exit']==d['runs'][0]['trace'][1]['o']
    rows=pair['rows']
    scores=ref['calls'][0]['scores']
    assert len(rows)==len(scores)*16
    for j,(root,w,first,score,n,a,l) in enumerate(rows):
        assert (root,w)==divmod(j,16) and first==(i+root+w)%2
        assert n>0 and score==scores[root][2][w] and min(a,l)>0
    if '--write' in sys.argv:
        save(path,pair)
    if '--compare' in sys.argv:
        old=json.load(gzip.open(path))
        assert stable(old['trace'])==stable(trace)
        assert [r[:5] for r in old['rows']]==[r[:5] for r in rows]
    out=dict(seed=d['seed'],cpu=trace['cpu_ns']/1e9,n=len(rows))
    for first in (None,0,1):
        sub=[x for x in rows if first is None or x[2]==first]
        for tag,value in [('A',-2),('L',-1)]:
            key=tag if first is None else tag+('_Afirst' if first==0 else '_Lfirst')
            out[key]=sum(x[value] for x in sub)/1e9
    print(out,flush=True)
    return out


def group(i):
    return [paired(i),paired(i+3)]


if __name__=='__main__':
    with ThreadPoolExecutor(3) as pool:
        rows=sorted([r for group_rows in pool.map(group,[1,2,3]) for r in group_rows],key=lambda r:r['seed'])
    report=dict(rows=rows,paired=estimate(rows,'A'))
    for order in ['Afirst','Lfirst']:
        report[order]=1-sum(r['L_'+order] for r in rows)/sum(r['A_'+order] for r in rows)
    print(report['paired'],report['Afirst'],report['Lfirst'])
    path=BASE/'cells.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(report,indent=2)+'\n')
    if '--check' in sys.argv:
        assert report==json.loads(path.read_text())
