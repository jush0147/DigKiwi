"""Independent first-lock reachability of the top garbage hole after each swap."""
import argparse
from collections import Counter,deque
import csv
import gzip
import json
from pathlib import Path

from jstris_replay.simulator import PIECE_DEFS, get_occupied_cells

from probe import calls, save

ID={d['name']:i for i,d in PIECE_DEFS.items()}


def dig(o,piece):
    """BFS in the engine input language. SD travels to contact. No timed gravity."""
    pid=ID[piece]
    d=PIECE_DEFS[pid]
    rows=o['rows'][::-1]
    assert not any(rows[:4])
    y_target=20-o['garbage_rows']
    cells=[get_occupied_cells(pid,r,0,0) for r in range(4)]
    def valid(x,y,r):
        for j,i in cells[r]:
            if not 0<=x+i<10 or y+j>=20:
                return False
            if y+j>=0 and rows[y+j] & (1<<(x+i)):
                return False
        return True
    def neighbors(x,y,r):
        for dx,key in [(-1,'Left'),(1,'Right')]:
            if valid(x+dx,y,r):
                yield (x+dx,y,r),key
        for dr,key in [(1,'CW'),(-1,'CCW'),(2,'Rot180')]:
            nr=(r+dr)%4
            for dx,dy in d['kicks'][r][dr]:
                if valid(x+dx,y-dy,nr):
                    yield (x+dx,y-dy,nr),key
                    break
    start=(*d['spawn'],0)
    seen={start}
    work=deque([(start,[])])
    while work:
        (x,y,r),path=work.popleft()
        end=y
        while valid(x,end+1,r):
            end+=1
        if any(end+j==y_target for j,i in cells[r]):
            return path+['HD']
        for nxt,key in [((x,end,r),'SD'),*neighbors(x,y,r)]:
            if nxt not in seen:
                seen.add(nxt)
                work.append((nxt,path+[key]))
    return None


def check(o):
    direct=dig(o,o['current'])
    if direct or o['hold']==o['current']:
        return direct
    assert o['hold']
    swap=dig(o,o['hold'])
    return ['Hold']+swap if swap else None


def run(folder,binary):
    with (folder/'matched.csv').open() as f:
        table=list(csv.DictReader(f))
    with gzip.open(folder/'consequences.jsonl.gz') as f:
        cases=list(map(json.loads,f))
    items=[s['path'][0]['observation'] for pair in cases for s in pair]
    features=calls(binary,items)
    out=[]
    for row,pair in zip(table,cases,strict=True):
        for arm,s in zip(['pivot','reach'],pair,strict=True):
            o=s['path'][0]['observation']
            x=features[len(out)]
            first=check(o)
            out.append(dict(i=row['i'],t=row['t'],arm=arm,voids=x[1],covered=x[2],
                            beam1=x[52],actual=int(bool(first)),keys=' '.join(first or [])))
    save(out,folder/'access.csv')
    print(Counter((r['beam1'],r['actual']) for r in out))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('binary',type=Path)
    run(**vars(p.parse_args()))
