"""A second movement engine, with a minimal deterministic 100L fixture."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from jstris_replay import simulator
from five import bags

assert sha256(Path(simulator.__file__).read_bytes()).hexdigest()=='ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74'
pieces={d['name']:i for i,d in simulator.PIECE_DEFS.items() if d['name'] in 'IOTSZJL'}


class Fixture(simulator.JstrisSimulator):
    def __init__(self,holes):
        self.meta=SimpleNamespace(base_block_set=0)
        self.deadline=[0]*10
        self.matrix=[[0]*10 for _ in range(11)]
        self.reached_end=False
        self.finesse=self.used_180=0
        self.g=9
        # Deliberately choose a different tail from the JS checker.
        stream=list(map(int,holes))
        while len(stream)<9:
            stream.append((stream[-1]+3)%10)
        self.last=stream[-1]
        for x in stream:
            self.matrix.append([int(i!=x) for i in range(10)])

    def play(self,p,path):
        self.active_piece_id=pieces[p]
        self.set_current_piece_to_default_pos()
        assert not self.reached_end and not self.check_intersection(self.active_x,self.active_y)
        assert path[-1]=='HD'
        for k in path[:-1]:
            if k in ('Left','Right'):
                assert self.move_current_block(1 if k=='Right' else -1)
            else:
                assert self.rotate_current_block({'CW':1,'Rot180':2,'CCW':-1}[k])
        self.update_ghost_piece()
        mat=simulator.PIECE_DEFS[self.active_piece_id]['blocks'][self.active_rot]
        for r,line in enumerate(mat):
            for c,v in enumerate(line):
                if v:
                    j,x=self.ghost_y+r,self.ghost_x+c
                    assert 0<=j<20 and 0<=x<10 and not self.matrix[j][x]
                    self.matrix[j][x]=1
        removed=[i for i,row in enumerate(self.matrix) if all(row)]
        d=sum(j>=20-self.g for j in removed)
        assert d==int(p!='O')
        self.g-=d
        self.matrix=[[0]*10 for _ in removed]+[v for v in self.matrix if not all(v)]
        assert self.g>=4
        if not removed:
            while self.g<9:
                self.last=(self.last+3)%10
                assert not any(self.matrix.pop(0))
                self.matrix.append([int(x!=self.last) for x in range(10)])
                self.g+=1
        return d


def verify(folder):
    seen=set()
    count=Counter()
    locks=0
    for s,z,route in json.loads(gzip.decompress((folder/'routes.json.gz').read_bytes())):
        assert z in ('37815','62184') and (s,z) not in seen
        seen.add((s,z))
        count[z]+=1
        f=Fixture(z)
        source=list(s)
        hold=None
        digs=0
        for keys in route:
            p=source.pop(0)
            if keys[0]=='Hold':
                p,hold=hold or source.pop(0),p
                keys=keys[1:]
            assert digs<5
            digs+=f.play(p,keys)
            locks+=1
        assert digs==5 and len(route) in (5,6)
    assert {s for s,_ in seen}==set(bags)
    out=dict(counts=count,union=len(bags),routes=len(seen),locks=locks,failures=0)
    (folder/'verified.json').write_text(json.dumps(out,indent=2)+'\n')
    print(out)


if __name__=='__main__':
    assert __debug__
    verify(Path(sys.argv[1]))
