"""Replay the case with a second physics engine and a different garbage tail."""
import hashlib
from types import SimpleNamespace
import json, sys
from pathlib import Path
from public import PIECES
from jstris_replay import simulator as sim

assert hashlib.sha256(Path(sim.__file__).read_bytes()).hexdigest()=='ed6a70f4c1f866ab51dc95b6eb3d3979a8d88050cf61b14a955b23d7acb82f74'
ids={v['name']:k for k,v in sim.PIECE_DEFS.items() if v['name'] in PIECES}

class Game(sim.JstrisSimulator):
    def __init__(self,o):
        self.meta=SimpleNamespace(base_block_set=0)
        self.deadline=[0]*10
        self.matrix=[[(m>>x)&1 for x in range(10)] for m in reversed(o['rows'])]
        self.reached_end=False
        self.finesse=self.used_180=0
        self.g=o['garbage_rows']
        self.last=self.matrix[-1].index(0)
    def start(self,p):
        self.active_piece_id=ids[p]
        self.set_current_piece_to_default_pos()
        assert not self.reached_end and not self.check_intersection(self.active_x,self.active_y)
    def play(self,source,hold,step):
        keys=step['keys']
        self.start(source)
        if keys[0]=='Hold':
            hold,source=source,hold
            self.start(source)
            keys=keys[1:]
        assert source==step['piece'] and keys[-1]=='HD'
        for k in keys:
            if k in ('Left','Right'):
                assert self.move_current_block(1 if k=='Right' else -1)
            elif k in ('SD','HD'):
                self.update_ghost_piece()
                self.active_x,self.active_y=self.ghost_x,self.ghost_y
            else:
                assert self.rotate_current_block({'CCW':-1,'CW':1,'Rot180':2}[k])
        shape=sim.PIECE_DEFS[self.active_piece_id]['blocks'][self.active_rot]
        cells=[]
        for r,m in enumerate(shape):
            for j,x in enumerate(m):
                if x:
                    y,c=self.active_y+r,self.active_x+j
                    assert 0<=y<20 and 0<=c<10 and not self.matrix[y][c]
                    self.matrix[y][c]=1
                    cells.append([19-y,c])
        assert sorted(cells)==sorted(step['cells'])
        full=[i for i,m in enumerate(self.matrix) if all(m)]
        gain=sum(i>=20-self.g for i in full)
        assert gain==step['digs']
        self.g-=gain
        self.matrix=[[0]*10 for i in full]+[m for m in self.matrix if not all(m)]
        assert self.g>=3
        if not full:
            while self.g<9:
                self.last=(self.last+3)%10
                assert not any(self.matrix.pop(0))
                self.matrix.append([int(i!=self.last) for i in range(10)])
                self.g+=1
        assert [sum(x<<j for j,x in enumerate(m)) for m in self.matrix[::-1][self.g:] if any(m)]==step['cap']
        return hold

def verify(folder):
    o=json.loads((folder/'case.json').read_bytes())['initial']
    traces=json.loads((folder/'routes.json').read_bytes())
    moves=buttons=0
    policy={}
    for r in traces:
        game=Game(o)
        h=o['hold']
        q=o['current']+''.join(o['next'])+r['pair']+'O'
        for t,step in enumerate(r['states']):
            # A common action until the public histories diverge.
            kind='fast' if r['kind'] in 'IJL' else r['kind']
            key=(kind,t,r['pair'][:t])
            assert policy.setdefault(key,step['keys'])==step['keys']
            h=game.play(q[t],h,step)
            moves+=1
            buttons+=len(step['keys'])
    result=dict(paths=len(traces),locks=moves,keys=buttons,mismatch=0)
    (folder/'checked.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)

if __name__=='__main__':verify(Path(sys.argv[1]))
