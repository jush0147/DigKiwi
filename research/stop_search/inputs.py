"""The search sees only public game inputs. No archive IDs or reference answers."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(1,str(HERE.parent/'attainable'))
from data import forms,packet,panel,encode,PIECES
from forms import RULES

def rules():
    yield from forms()
    for p in PIECES:
        info=RULES[p]
        yield info['spawn']
        pts=info['coords']
        for r in range(4):
            yield [v for xy in pts for v in xy]
            for delta in (1,3,2):
                kicks=([(0,0)] if p=='O' else [(0,0),[(1,0),(0,1),(-1,0),(0,-1)][r]]
                       if delta==2 else info['kicks'][('>' if delta==1 else '<')+str((r+delta)%4)])
                yield [len(kicks),*(v for xy in kicks for v in xy)]
            pts=[(info['width']-1-x,y) for y,x in pts]

def line(o):
    assert o['remaining']>=16 and 7<=o['garbage_rows']<=9
    return (*packet(o),o['garbage_rows'])

if __name__=='__main__':print(encode([*rules(),*map(line,panel().values())]),end='')
