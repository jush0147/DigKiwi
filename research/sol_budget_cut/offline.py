"""Evaluate frozen 100L traces. Only public observations go to the filter."""
import csv,gzip,json,sys,subprocess,time,resource
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent/'data'
ROOT=D.parents[2]
BIN=ROOT/'target/release/examples/sol_budget_cut'
BAG='IOTSZJL'


def obs(n,r,g,rows,q,h,deadline=False):
    k=(n+6+int(bool(h)))%7
    assert len(q)==6 and len(set(q[6-k:]))==k
    return dict(n=n,g=g,r=r,rows=rows,q=list(map(BAG.index,q)),
                h=BAG.index(h) if h else None,deadline=deadline,
                mask=sum(1<<i for i,v in enumerate(BAG) if v not in q[6-k:]))


def batch(states):
    lines=''.join(json.dumps(v)+'\n' for v in states)
    raw=subprocess.check_output([BIN],input=lines,text=True)
    out=list(map(json.loads,raw.splitlines()))
    assert len(states)==len(out)
    return out


def witness():
    stats={}
    for f in sorted((ROOT/'research/wp_phase5_compat').glob('cert_*pcs.csv')):
        a=list(csv.DictReader(f.open()))
        states=[]
        for n,(last,now) in enumerate(zip(a,a[1:]),1):
            rows=[int(x,16) for x in last['board_hex_after'].split(':')]
            assert int(last['lost_cells_cum'])==0
            h=now['hold_before']
            states.append(obs(n,int(last['rem_g_after']),int(last['g_rows_after']),rows,
                              now['next5_before'],h if h!='-' else None))
        answers=batch(states)
        assert all(s>=0 and 'Excluded' not in (one[0],six[0]) for s,one,six,_ in answers)
        stats[f.name]=Counter(v[2][0] for v in answers)
    assert len(stats)==2
    return stats


def historical(game):
    states=[]
    cpu=[]
    r=100
    for n,t in enumerate(game['turns'][:162]):
        b=t['before']
        rows=[sum((x!='.')<<j for j,x in enumerate(row)) for row in b['board_bottom_up']]
        v=obs(n,r,b['garbage'],rows,b['current_and_next_five'],b['hold'],bool(b['deadline'].strip()))
        assert v['mask']==b['bag_mask']
        states.append(v)
        cpu.append(t['performance']['cpu_ns'])
        r-=t['dug']
    a=batch(states)
    basic,src,one,six=[next(i for i,(v,z) in enumerate(zip(states,a)) if cond(v,z))
        for cond in (lambda v,z:v['n']+v['r']>161, lambda v,z:z[0]<0,
                     lambda v,z:z[1][0]=='Excluded',lambda v,z:z[2][0]=='Excluded')]
    result=dict(seed=game['seed'],basic=basic,source=src,one=one,six=six,
                saved=src-six,saved_ns=sum(cpu[six:src]),baseline_ns=sum(cpu[:src]),
                check_ns=sum(z[3] for z in a[:six+1]),
                unknown=sum(z[2][0]=='Unknown' for z in a[:six+1]),
                attempts=[[v,z] for v,z in zip(states[:src+1],a) if z[0]<=2])
    print(game['seed'],basic,src,one,six,a[six],result['unknown'])
    return result


if __name__=='__main__':
    start=time.monotonic()
    w=witness()
    print(w)
    games=[a for a in map(json.loads,gzip.open(ROOT/'research/visible100_baseline/data/primary.jsonl.gz')) if a['scope']=='A']
    assert len(games)==8
    hist=[historical(a) for a in games[:int(sys.argv[1])]]
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    stats=dict(cpu=time.process_time()+usage.ru_utime+usage.ru_stime,wall=time.monotonic()-start,
               oracle=w,hist=hist)
    if len(hist)==8:
        (D/'history.json').write_text(json.dumps(stats,indent=1)+'\n')
