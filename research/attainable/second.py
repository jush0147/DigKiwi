"""Pinned replay-reconstructor movement. Separate garbage refill for short wells."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'exit_cost'))
from check import Game,sim

class Replay(Game):
    def __init__(self,o):
        super().__init__(o)
        self.remaining=o['remaining']

    def play(self,p,h,step):
        self.start(p)
        keys=step['keys']
        if keys[0]=='Hold':
            p,h=h,p
            self.start(p)
            keys=keys[1:]
        assert p==step['piece'] and keys[-1]=='HD'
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
        for a,row in enumerate(shape):
            for b,value in enumerate(row):
                if not value:continue
                y,x=a+self.active_y,b+self.active_x
                assert 0<=y<20 and 0<=x<10 and not self.matrix[y][x]
                self.matrix[y][x]=1
                cells.append([19-y,x])
        assert sorted(cells)==sorted(step['cells'])
        digs=sum(all(r) for r in self.matrix[-self.g:])
        assert digs==step['digs']
        self.g-=digs
        self.remaining-=digs
        kept=[r for r in self.matrix if not all(r)]
        target=9 if len(kept)==20 else self.g+int(digs>0 and self.g<3)
        while self.g<min(self.remaining,target):
            self.last=(self.last+3)%10
            kept.append([int(x!=self.last) for x in range(10)])
            self.g+=1
        assert not any(any(r) for r in kept[:-20])
        self.matrix=[[0]*10 for _ in range(20-len(kept))]+kept[-20:]
        masks=[sum(v<<x for x,v in enumerate(row)) for row in reversed(self.matrix[:-self.g])]
        assert [v for v in masks if v]==step['cap']
        return h
