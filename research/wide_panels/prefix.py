"""Optional second pass. Check all branch decisions (stop/continue) against
portable-build scores and reconstruct every continued prefix from raw keys.
No action from this script is returned to the player.
"""
from functools import lru_cache
import gzip
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

from games import cpu, load
from panels import HERE, SIZE, save, sha
from preflight import EXE
import replay
import study

RULES=json.loads(Path('support/guideline.json').read_bytes())['minos']


@lru_cache(None)
def shape(piece,rot):
    return tuple(replay.physics.cells(piece,rot))


def lock(rows,p,keys):
    spec=RULES[p]
    i,j=spec['spawn']
    rot=0

    def fits(y,x,r):
        for a,b in shape(p,r):
            if not 0<=x+b<10 or y+a<0 or (y+a<20 and rows[y+a]&(1<<(x+b))):
                return False
        return True

    assert fits(i,j,rot)
    for key in keys+'H':
        if key in 'HS':
            while fits(i-1,j,rot):
                i-=1
        elif key in 'RL':
            j+=1 if key=='R' else -1
            assert fits(i,j,rot)
        else:
            r=(rot+{'C':1,'W':-1,'2':2}[key])%4
            if key=='2':
                kicks=[(0,0)]
                if p!='O':
                    kicks.append([(1,0),(0,1),(-1,0),(0,-1)][rot])
            else:
                kicks=spec['kicks'].get(('>' if key=='C' else '<')+str(r),[(0,0)])
            i,j=next((i+di,j+dj) for di,dj in kicks if fits(i+di,j+dj,r))
            rot=r
    for y,x in shape(p,rot):
        assert 0<=y+i<20
        rows[y+i]|=1<<(j+x)


def observations(seed,entry):
    src,holes=replay.pieces(seed),replay.holes(seed)
    q=[next(src) for _ in range(6)]
    board=[next(holes) for _ in range(9)][::-1]+[0]*11
    g,rem,held=9,100,None
    checks={0:(0,entry['a'])}
    checks.update({t:(d,s) for t,d,s in entry['marks']})
    keys=entry['path'].split('H')
    assert keys.pop()=='' and len(keys)==entry['locks']
    for t,k in enumerate(keys+[None]):
        if t in checks:
            d,s=checks[t]
            assert d==100-rem
            yield dict(rows=board.copy(),hold=held,current=q[0],next=q[1:],
                       locked=t,remaining=rem,garbage_rows=g),s
        if k is None:
            break
        p=q.pop(0)
        if k.startswith('O'):
            k=k[1:]
            held,p=p,held or q.pop(0)
        lock(board,p,k)
        digs=board[:g].count(1023)
        lines=board.count(1023)
        assert digs<=1
        rem-=digs
        g-=digs
        board=[r for r in board if r!=1023]+[0]*lines
        for _ in range(min(rem-g,9-g if not lines else int(digs and g<3))):
            assert board.pop()==0
            board.insert(0,next(holes))
            g+=1
        while len(q)<6:
            q.append(next(src))
    assert 100-rem==entry['digs']


def check(root,tag,binary):
    start,before=time.time(),cpu()
    src=study.panel_block(tag)
    raw=gzip.decompress((root/'shards'/(tag+'.bin.gz')).read_bytes())
    meta=load(root/'shards'/(tag+'.json'))
    assert meta['sha256']==sha(raw)
    entries=json.loads(raw[SIZE:])
    result=subprocess.check_output([binary,'hist'],input=src)
    assert len(result)==SIZE
    table=bytes(int(i>=study.GATES[0][1]) for i in range(256))
    assert result.translate(table)==raw[:SIZE].translate(bytes([0]+[1]*255))
    hist=[result.count(i) for i in range(256)]
    assert sum(hist)==SIZE
    wanted,lines=[],[]
    for r in entries:
        assert r['a']==result[r['i']]
        seed,=struct.unpack_from('<Q',src,8*r['i'])
        for o,s in observations(seed,r):
            lines.append(json.dumps(o).encode()+b'\n')
            wanted.append(s)
    scores=subprocess.check_output([binary,'rate'],input=b''.join(lines))
    assert list(map(int,scores.split()))==wanted
    if tag[1:]=='00':
        pilot=json.loads(gzip.decompress((HERE/'check'/(tag[0]+'.pilot.json.gz')).read_bytes()))
        assert len(pilot)==len(entries)
        for p,r in zip(pilot,entries):
            assert p['i']==r['i'] and p['a']==r['a']
            n=min(len(r['marks']),2)
            assert p['marks'][:n]==r['marks'][:n]
            small,large=sorted([p['path'],r['path']],key=len)
            assert large.startswith(small)
    save(root/'control'/(tag+'.json'),dict(tag=tag,start=start,screen_sha256=sha(raw),
        hist=hist,opening_sha256=sha(result),score_sha256=sha(scores),n=len(entries),
        locks=sum(r['locks'] for r in entries),observations=len(lines),
        exe=sha(binary.read_bytes()),end=time.time(),cpu_s=cpu()-before))


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])
    binary=root/'generic/release'/EXE
    for tag in sys.argv[2:] or study.JOBS:
        while not (root/'shards'/(tag+'.json')).exists():
            time.sleep(5)
        if not (root/'control'/(tag+'.json')).exists():
            check(root,tag,binary)
        print(tag,flush=True)
