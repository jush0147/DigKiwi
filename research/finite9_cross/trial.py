"""First-disagreement factorial study. No outcome-dependent sampling."""
import gzip
import json
from pathlib import Path
import resource
import subprocess
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE/'data'
ARMS = ('SS', 'SC', 'CS', 'CC')


def source(i):
    return dict(seed=14617001001+i, stage=[0,10,40,60][i%4])


def request(i, roll):
    return dict(source(i), roll=[t['inputs'] for t in roll],
                cross_worlds=[14627001001+4*i+j for j in range(4)])


def call(req, limit=None):
    limit = limit or (100 if "roll" in req else 45)
    return json.loads(subprocess.check_output([
        'prlimit', f'--cpu={limit}:{limit}', '--', ROOT/'target/release/examples/full_cheese',
        '--projection'], input=json.dumps(req), text=True, cwd=ROOT, timeout=350))


def check_obs(v, pieces, holes):
    q = v['current_and_next_five']
    assert len(q)==6 and not v['deadline'].strip()
    phase = v['revealed']%7
    assert v['bag_mask']==127-sum(1 << 'IOTSZJL'.index(c) for c in q[6-phase:])
    for j,c in enumerate(q, v['revealed']-6):
        assert pieces.setdefault(j,c)==c
    g = v['garbage']
    for j,row in enumerate(v['board_bottom_up'][:g][::-1], v['spawned']-g):
        assert row.count('G')==9 and row.count('.')==1
        assert holes.setdefault(j,row.index('.'))==row.index('.')
    assert all(holes[j]!=holes[j-1] for j in holes if j-1 in holes)


def validate(row, offset=0, *, source_offset=0):
    i,g = row['i'],row['game']
    expected=request(i,row["roll"])
    expected["seed"]+=source_offset
    expected["cross_worlds"]=[v+offset for v in expected["cross_worlds"]]
    assert row["request"]==expected
    assert g['entry']['garbage']==9 and g['entry']['spawned']-9>=source(i)['stage']
    logs, prefix = g['decisions'], g['prefix']
    k=len(prefix)
    split=bool(g['worlds'])
    assert len(g['worlds'])==(4 if split else 0)
    assert len(g['proposals'])==k+int(split)
    assert g['entry']==logs[0]['before']
    for j,(s,c) in enumerate(g['proposals']):
        assert not logs[s]['cover'] and logs[c]['cover']
        assert logs[s]['before']==logs[c]['before']
        assert (logs[s]['placement']==logs[c]['placement'])==(j<k)
        if j<k:
            assert prefix[j]['id']==s
    for d in logs:
        place=d['placement']
        assert len(set(map(tuple,place['cells'])))==4
        if d['cover']:
            assert d['nodes']==d['trace']['expanded']
            assert not any(p['feature_extractions'] for p in d['search']['phases'])
        else:
            assert d['search']['branches']['actual_remaining']==d['before']['garbage']
    for w in g['worlds'] or [None]:
        pieces,holes={},{}
        for a in ARMS:
            seq=prefix+(w[a]['turns'] if split else [])
            if split:
                assert seq[k]['id']==g['proposals'][-1][int(a[0]=='C')]
            rem=9
            drawn=g['entry']['revealed']
            cells=sum(c!='.' for r in g['entry']['board_bottom_up'][9:] for c in r)
            for j,t in enumerate(seq):
                d=logs[t['id']]
                if j>k:
                    assert d['cover']==(a[1]=='C')
                obs=d['before']
                assert rem==obs['garbage'] and drawn==obs['revealed']
                check_obs(obs,pieces,holes)
                assert t['inputs'][-1]=='HD'
                assert d['placement']['use_hold']==(t['inputs'][0]=='Hold')
                empty=d['placement']['use_hold'] and obs['hold'] is None
                assert bool(t['after_empty_hold'])==empty
                if empty:
                    after=t['after_empty_hold']
                    assert after['revealed']==drawn+1 and after['hold']==obs['current_and_next_five'][0]
                    check_obs(after,pieces,holes)
                drawn+=1+int(empty)
                cells+=4-t['dug']-10*(t['lines']-t['dug'])
                assert cells==t['cells']
                rem-=t['dug']
            assert rem==0
            if split:
                assert w[a]['exit']['revealed']==drawn and w[a]['exit']['garbage']==0
                assert w[a]['live_exit']['garbage']==sum(t['live_added'] for t in seq)
                check_obs(w[a]['exit'],pieces,holes)
                check_obs(w[a]['live_exit'],pieces,holes)


def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime


def batch(lo):
    start=cpu()
    ids=range(lo,lo+4)
    with ThreadPoolExecutor(4) as pool:
        rolls=list(pool.map(call,map(source,ids)))
        reqs=[request(i,r[0]) for i,r in zip(ids,rolls)]
        games=list(pool.map(call,reqs))
    rows=[]
    for i,req,(roll,ticks),game in zip(ids,reqs,rolls,games):
        row=dict(i=i,request=req,roll=roll,roll_ticks=ticks,game=game)
        validate(row)
        rows.append(row)
    with gzip.open(DATA/f'batch{lo}.jsonl.gz','wt') as f:
        for row in rows:
            print(json.dumps(row),file=f)
    elapsed=cpu()-start
    print(lo,'CPU',elapsed,'split',sum(bool(g['worlds']) for g in games),flush=True)
    return elapsed


if __name__=='__main__':
    total=batch(0)
    if total>=240:
        raise SystemExit('pilot stop')
    for lo in range(4,24 if total<160 else 16,4):
        if total>=1100:
            raise SystemExit('CPU stop')
        total+=batch(lo)
