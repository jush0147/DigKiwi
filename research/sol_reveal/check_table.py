"""Replay each cell using the separate Sol lock implementation and integrate exactly."""
import gzip
import json
import sys
import time
from collections import Counter
from pathlib import Path
from itertools import product

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'sol_p1'))
from check import lock, BAG

DATA = HERE / 'data'
MODES = [('D7',7),('D6',6),('wide',7)]


def advance(rows, held, current, cmd, y=None):
    before = sum(row.count('G') for row in rows)//9
    cells = sum(10-row.count('.') for row in rows)
    new, held = lock(rows, held, current, cmd)
    g = sum(row.count('G') for row in new)//9
    dug = before-g
    diff = cells+4-sum(10-row.count('.') for row in new)
    assert diff%10 == 0 and 0 <= dug <= min(1,diff//10)
    add = 9-g if diff == 0 else int(dug and g<3)
    if y is not None:
        assert dug == add == 1
    for _ in range(add):
        prev = new[0].index('.')
        # Deliberately use different legal deeper holes than the generator.
        col = y if y is not None else (prev+7)%10
        assert col != prev
        new = ['G'*col+'.'+'G'*(9-col)]+new
    assert len(new)<=15
    return new, held, dug, g+add


def argmax(values):
    return [i for i,v in enumerate(values) if v == max(values)]


def integrate(values, weights):
    # values indexed by hole, then common action. All numerators are integers.
    ids = list(values)
    assert set(ids)==set(weights)
    count = len(values[ids[0]])
    assert all(len(row)==count and count for row in values.values())
    conditional = {y:argmax(values[y]) for y in ids}
    common = set.intersection(*(set(v) for v in conditional.values()))
    marginal = [sum(weights[y]*values[y][b] for y in ids) for b in range(count)]
    delay = max(marginal)
    adapt = sum(weights[y]*max(values[y]) for y in ids)
    assert adapt >= delay and (adapt==delay)==bool(common)
    return dict(A=adapt,D=delay,gain=adapt-delay,common=sorted(common),
                adapt_b=conditional,delay_b=argmax(marginal),values=values)


def coverage(o,weights):
    # A post-hoc identity only for a table satisfying this shape.
    columns = list(zip(*o['values'].values(),strict=True))
    assert all(len(set(col))==1 or min(col)==3 and max(col)==4 for col in columns)
    sets = [[y for y,row in o['values'].items() if row[j]==4] for j in range(len(columns))]
    union = set().union(*sets)
    mass = lambda ys:sum(weights[y] for y in ys)
    assert o['gain']==mass(union)-max(map(mass,sets))
    return sets


def inspect(r):
    q = ''.join(BAG[c] for c in r['q'])
    assert len(q)==6 and len(r['prefix'])==r['n'] and 161-r['n']-r['r']>=0
    k = (r['n']+7)%7
    assert r['mask']==sum(1<<i for i,c in enumerate(BAG) if c not in q[6-k:])
    ws = [i for i in range(7) if r['mask']>>i&1]
    weights = {y:1 if y in (0,9) else 2 for y in range(10) if y != r['rows'][0].index('.')}
    roots = sorted({v['a'] for v in r['table']})
    assert roots==list(range(len(roots))) and 2<=len(roots)<=3
    cells = {(v['a'],v['w'],v['y']):v for v in r['table']}
    assert len(cells)==len(r['table']) and set(cells)==set(product(roots,ws,weights))
    origin = {}
    actions = {}
    traces = Counter()
    for (a,w,y),v in cells.items():
        assert origin.setdefault(a,v['root'])==v['root']
        board,h,_,_ = advance(r['rows'],BAG[r['h']],q[0],v['root'],y)
        for m,(_,t) in enumerate(MODES):
            menu = [col[m][0][0] for col in v['cells']]
            assert menu==actions.setdefault(a,menu) and len(menu)==len(set(map(tuple,menu)))
            for col in v['cells']:
                rows,held,d = board,h,1
                times = [1]
                for i,(keys,got,height,visible) in enumerate(col[m],1):
                    assert d<4
                    rows,held,dug,g = advance(rows,held,(q+BAG[w])[i],keys)
                    d += dug
                    if dug:
                        times.append(i+1)
                    assert (d,len(rows),g)==(got,height,visible)
                assert i+1<=t and (i+1==t or d==4)
                traces[(m,tuple(times))]+=1
    assert origin[0]==r['inc']
    total = sum(weights.values())*len(ws)
    result = dict(seed=r['seed'],den=total,origin=origin,second=actions,
                  traces=sum(traces.values()),weights=weights)
    for m,(name,_) in enumerate(MODES):
        arms = []
        for a in roots:
            obs = {BAG[w]:integrate({y:[v[m][-1][1] for v in cells[a,w,y]['cells']]
                                     for y in weights},weights) for w in ws}
            for item in obs.values():
                item['fourth_dig_holes']=coverage(item,weights)
            arms.append(dict(by_W=obs,**{k:sum(v[k] for v in obs.values()) for k in ('A','D','gain')}))
        a_best,d_best = [argmax([arm[k] for arm in arms]) for k in ('A','D')]
        result[name] = dict(arms=arms,adapt=a_best,delay=d_best,
                            switch=not set(a_best).intersection(d_best),
                            regret=arms[a_best[0]]['A']-arms[0]['A'])
        print(r['seed'],name,total,[(z['A'],z['D'],z['gain']) for z in arms],a_best,d_best)
    return result


def check():
    assert __debug__
    assert integrate({0:[2,0],1:[0,2]}, {0:1,1:2})['gain']==2
    assert integrate({0:[1,1],1:[0,1]}, {0:1,1:2})['common']==[1]
    demo=integrate({0:[4,3],1:[3,4]}, {0:1,1:2})
    assert coverage(demo,{0:1,1:2})==[[0],[1]] and demo['gain']==1
    summary={}
    for name,start in [('pilot',13912001001),('engineering',13912003001),
                       ('natural',13912002001),('stress',13912100001)]:
        constructed = name in ('engineering','stress')
        if constructed:
            src=list(map(json.loads,gzip.open(DATA/(name+'.jsonl.gz'))))
        else:
            src=json.load(gzip.open(DATA/(name+'.json.gz')))
        assert all(r['seed']==start+i for i,r in enumerate(src))
        assert len(src)==dict(pilot=4,natural=16,engineering=1000,stress=20000)[name]
        stats=dict(N=len(src),reject=Counter(r.get('reject','eligible' if 'inc' in r else 'miss') for r in src))
        if not constructed:
            stats.update(locks=sum(len(r['prefix']) for r in src),stages=list(map(sum,zip(*(r['stages'] for r in src)))))
        cases=[r for r in src if 'inc' in r]
        if cases:
            item,=cases
            raw=json.load(gzip.open(DATA/(name+'_table.json.gz')))
            assert dict(raw,table=None)==item
            stats['case']=inspect(raw)
        summary[name]=stats
    return json.dumps(summary,indent=2)+'\n'


if __name__=='__main__':
    s=check()
    if '--write' in sys.argv:
        (HERE/'results.json').write_text(s)
    else:
        assert s==(HERE/'results.json').read_text()
    print('process seconds',time.process_time())
