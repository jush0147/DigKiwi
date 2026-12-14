"""Next-hole lower bound on prep locks and on non-O prep, for standard low boards."""
from follow import *


def bound(o):
    g=o['g']
    assert 0<g<=9 and not o['deadline'] and o['h'] is not None
    hole=1023^o['rows'][g-1]
    assert hole.bit_count()==1
    need=0
    count=0
    for row in o['rows'][g:]:
        if not row&hole:
            break
        need+=10-row.bit_count()
        count+=1
    # Ignore the entire bound outside the protected rows. Even after refill
    # to nine, all counted rows must stay strictly below the deadline.
    if count+9>20:
        return dict(rows=0,vacant=0,prep=0,non_o=0)
    prep=(need+3)//4
    # Restrict the diagnostic to six guaranteed sources. The hidden next
    # draw cannot be used while Hold is occupied and only six locks occur.
    k=min(prep,6)
    usable_o=(o['h']==1)+o['q'][:k].count(1)
    return dict(rows=count,vacant=need,prep=prep,non_o=max(0,k-usable_o))


def inspect(trace):
    for i,step in enumerate(trace):
        b=bound(step[0])
        suffix=trace[i:i+b['prep']]
        assert all(t[3]==0 for t in suffix)
        if len(suffix)>=min(6,b['prep']):
            assert suffix==[] or suffix[-1][4]-(trace[i-1][4] if i else 0)>=b['non_o']
    b=bound(trace[6][0])
    wait=next((i for i,t in enumerate(trace[6:]) if t[3]),12)
    assert b['prep']<=12 and b['prep']<=wait
    return dict(b,blocked=int(b['rows']>0),wait_capped=wait,no_dig=int(wait==12))


def mean(rows):
    return {k:statistics.mean(r[k] for r in rows) for k in rows[0]}


def study():
    rows=[]
    for c in json.load(gzip.open(archive)):
        r=json.load(gzip.open(file('val',c['seed']%1000)))
        arms={k:[] for k in ('base','switch','fixed')}
        for (w,tr),ref in zip(c['traces'],r['results'],strict=True):
            assert w==ref['world']
            for name,t in zip(arms,[*ref['arms'][:2],tr],strict=True):
                arms[name].append(inspect(t))
        rows.append(dict(seed=r['seed'],**{k:mean(v) for k,v in arms.items()}))
    return dict(rows=rows,mean={k:mean([r[k] for r in rows]) for k in arms})


if __name__=='__main__':
    assert __debug__
    result=study()
    print(result['mean'])
    path=HERE/'obstruction.json'
    if '--write' in sys.argv:
        path.write_text(json.dumps(result,indent=2)+'\n')
    else:
        assert result==json.loads(path.read_text())
