"""Small certificates without the generated table or the two cover solvers."""
from functools import cache
import itertools
import json
import sys
from audit import pack, unpack, P
from native import invoke, query
from study import static

sys.path.insert(0, '../multi_return')
from replay import run, pad

with open('../../support/guideline.json') as f:
    shapes = json.load(f)['minos']


def direct(p,x,foot):
    shape = shapes[p]
    cells = shape['coords']
    for turn in ('','>','2','<'):
        i,j = min(cells)
        if tuple(sorted((y-i,c-j) for y,c in cells)) == foot:
            dx = x-j-shape['spawn'][1]
            return turn+'l'*(-dx)+'r'*dx+'!'
        cells = [(shape['width']-1-c,y) for y,c in cells]
    raise AssertionError


@cache
def moves(b,g,x,p,straight):
    # Unlike the full sweep, start with Stacker, including impossible queries.
    rows = unpack(b)
    geo = static(rows,x,p)
    legal = next(invoke('native',[query(rows,g,x,p,False)]))
    scalar = next(invoke('witness',[[rows,g,p]],'witness',str(x)))
    paths = {tuple(v):key for d,v,key,_ in scalar if d}
    assert sorted(paths) == sorted(tuple(v) for d,v in legal if d)
    assert {v for v,(s,_) in geo.items() if s} <= paths.keys() <= geo.keys()
    for v,(s,foot) in geo.items():
        if s:
            paths[v] = direct(p,x,foot)
    return sorted((pack(v),k) for v,k in paths.items() if not straight or geo[v][0])


def minimum(n,sets):
    for size in range(n+1):
        hit = [c for c in itertools.combinations(range(n),size)
               if all(set(c)&s for s in sets)]
        if hit:
            return hit


def scenario(w,h,suffixes,straight=False):
    front = {0:[]}
    for t,(p,x) in enumerate(zip(w,h,strict=True)):
        out = {}
        for b,pre in sorted(front.items()):
            for v,k in moves(b,9-t,int(x),p,straight):
                out.setdefault(v,pre+[('H' if not t else '')+k])
        front = out
    assert front
    boards = sorted(front)
    hist = {}
    def expand(i,b,keys,q,z):
        atom = (q[:len(z)],z)
        if z:
            hist.setdefault(atom,{}).setdefault(i,keys)
        if len(z)<len(q):
            for x in '0123456789':
                if x == (h+z)[-1]:
                    continue
                for v,k in moves(b,9-len(keys),int(x),q[len(z)],straight):
                    expand(i,v,keys+[k],q,z+x)
    for i,b in enumerate(boards):
        for q in suffixes:
            expand(i,b,front[b],q,'')
    total = {}
    for q in sorted({q for q,z in hist}):
        groups = {z:set(hit) for (w2,z),hit in hist.items() if q==w2}
        total[q] = [len(groups),minimum(len(boards),groups.values())]
    common = minimum(len(boards),[set(hit) for hit in hist.values()])
    print(w,h,suffixes,straight,'exits',len(boards),'joint',common,'widths',
          [(q,n,len(c[0])) for q,(n,c) in total.items()],flush=True)
    replays = []
    for (q,z),hit in sorted(hist.items()):
        pieces,garbage = pad('O'+w+q,h+z)
        for i,keys in hit.items():
            replays.append(dict(tag=f'{q}.{z}.{i}',pieces=pieces,garbage=garbage,keys=keys))
    # Also replay each attainable exit, even if it solves no requested continuation.
    pieces,garbage = pad('O'+w,h)
    for i,b in enumerate(boards):
        replays.append(dict(tag=f'..{i}',pieces=pieces,garbage=garbage,keys=front[b]))
    tracks = run(replays)
    for a in replays:
        q,z,i = a['tag'].split('.')
        path = tracks[a['tag']]
        assert pack(path[len(w)][2][:3])==boards[int(i)]
        assert [r[6] for r in path[:-1]]==list(w+q)
        for t,row in enumerate(path):
            assert row[:2]==[t,9-t] and not any(row[2][3:])
            if t:
                assert row[3]=='O'
            if t<len(path)-1:
                assert row[8]==1
        a['after'] = [r[2][:3] for r in path[1:]]
        a['clears'] = [r[7] for r in path[:-1]]
    return dict(prefix=w,holes=h,suffixes=suffixes,straight=straight,
                boards=list(map(unpack,boards)),summary=total,common=common,
                support=[[q,z,sorted(hit)] for (q,z),hit in sorted(hist.items())],
                replays=replays)


if __name__=='__main__':
    cases = [('J','2',['LI']), ('JSTZ','2945',['IL']),
             ('T','1',['IJLS'],True),('T','1',['IJLS']),
             ('SLT','128',['JIZ']),('JLSZT','23965',['I']),
             ('JLT','237',['SIZ']),
             ('JLT','237',[''.join(p) for p in itertools.permutations('ISZ')])]
    n = 0
    with open('target/examples','w') as f:
        for x in cases:
            z = scenario(*x)
            print(json.dumps(z,separators=(',',':')),file=f)
            n += len(z['replays'])
    print('from-start replays',n,'movement queries',moves.cache_info().misses)
