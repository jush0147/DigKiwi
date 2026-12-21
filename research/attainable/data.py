"""Public inputs in archived order. Four unrevealed types in the residual bag."""
import csv,sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'branching'))
from study import historical,unseen
from forms import PIECES,forms

def packet(o):
    g=o['garbage_rows']
    m=unseen(o)
    assert m.bit_count()==4 and g>=7 and o['hold'] and not any(o['rows'][g+6:])
    assert all(r.bit_count()==9 for r in o['rows'][:g])
    assert all(a!=b for a,b in zip(o['rows'][:g-1],o['rows'][1:g]))
    h=''.join(str((1023^r).bit_length()-1) for r in o['rows'][:g][::-1][:7])
    bag=''.join(p for j,p in enumerate(PIECES) if m>>j&1)
    q=o['hold']+o['current']+''.join(o['next'])
    assert sorted(q[-3:]+bag)==sorted(PIECES)
    return q,h,bag,*o['rows'][g:g+6]

def panel():
    games=list(historical(36))
    with (HERE.parent/'branching/development/longer.csv').open() as f:
        obs={(int(r['i']),int(r['t'])):games[int(r['i'])][int(r['t'])]['observation']
             for r in csv.DictReader(f) if int(r['n6'])==12}
    assert len(obs)==450
    return obs

def encode(items):
    return ''.join(' '.join(map(str,v))+'\n' for v in items)

if __name__=='__main__':
    for (i,t),o in panel().items():print(i,t,*packet(o))
