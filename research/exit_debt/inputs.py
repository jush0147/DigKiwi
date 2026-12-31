"""Generate the common public board and each possible six-letter prefix."""
import sys
sys.path.insert(0, '../o_choice')
from reversal import o, q, h, TYPES
from make import emit
from itertools import permutations

assert h[:9]==[1,0,5,4,0,5,6,4,6] and q=='OTJZSIL'
def windows():
    for a,b in permutations(TYPES,2):
        for c in (TYPES if a+b=='OS' else ['']):
            if c in (a,b):
                continue
            yield a+b+c, o['hold'], [1016], h[:7], q+a+b+c
    for p in permutations(TYPES,6):
        yield ''.join(p), o['hold'], [1016], h[:9], q+''.join(p)

if __name__=='__main__':
    emit(windows())
