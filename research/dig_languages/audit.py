"""Independently reconstruct the relaxation, confirm every unresolved cell."""
import sys
from collections import Counter, defaultdict

sys.path.insert(0, '../contact_transfer')
from native import invoke, query
from study import static

P = 'IJLSTZ'


def pack(rows):
    assert len(rows) <= 3
    return sum(r << (10*i) for i,r in enumerate(rows))


def unpack(b):
    return [(b >> j) & 1023 for j in (0,10,20)]


def stream():
    with open('target/table') as f:
        for row in f:
            a,b,j,*z = map(int,row.split())
            assert len(z)%3 == 0
            yield a,b,j,list(zip(z[::3],z[1::3],z[2::3]))


def geometry():
    front = {(0,0)}
    rows = stream()
    stats = Counter()
    todo = []
    for n in range(6):
        nxt = set()
        for used,b in sorted(front):
            for j,p in enumerate(P):
                if used >> j & 1:
                    continue
                a,c,k,edges = next(rows)
                assert (a,c,k) == (used,b,j)
                mats = unpack(b)
                by = defaultdict(dict)
                for x,v,grade in edges:
                    assert v not in by[x] and grade in (0,1,2)
                    by[x][v] = grade
                    nxt.add((used | (1<<j),v))
                for x in range(10):
                    tab = static(mats,x,p)
                    assert {pack(z):d for z,(d,_) in tab.items()} == {
                        v:(grade==2) for v,grade in by[x].items()}
                    stats['checked'] += 1
                    if any(d<2 for d in by[x].values()):
                        todo.append((query(mats,9-n,x,p,False),sorted(
                            v for v,d in by[x].items() if d>=1)))
                    else:
                        stats['equal_bounds'] += 1
        front = nxt
    assert not list(rows)
    stats['native'] = len(todo)
    print(dict(stats),flush=True)
    # Separate Stacker BFS at the actual spawn height. Only D outcomes matter.
    for i in range(0,len(todo),1000):
        batch = todo[i:i+1000]
        for (case,expected),out in zip(batch,invoke('native',(t for t,_ in batch)),strict=True):
            assert sorted(pack(z) for d,z in out if d) == expected, case
    print('All transitions confirmed.')


if __name__ == '__main__':
    geometry()
