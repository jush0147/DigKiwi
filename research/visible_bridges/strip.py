"""Independent check of the 989/OZ lower bound. No path or gravity search.
Rows 0 and 1 denote the two ordinary lines that must be cleared, tracked
by identity even when line 1 falls to the floor. Discard all higher cells
except the collision test between the second and last digging pieces.
"""
from itertools import permutations
import json
from pathlib import Path

RULES = json.loads(Path('../../support/guideline.json').read_text())['minos']
ALL = (1 << 20) - 1

def rotations(p):
    coords = RULES[p]['coords']
    for _ in range(4):
        y = min(i for i, j in coords)
        left = min(j for i, j in coords)
        right = max(j for i, j in coords)
        for x in range(-left, 10 - right):
            yield frozenset((i-y, j+x) for i, j in coords)
        coords = [(j,-i) for i, j in coords]

def tails(p, h):
    return {frozenset((i-1,j) for i,j in cells if i)
            for cells in rotations(p) if {j for i,j in cells if i == 0} == {h}}

def project(cells, base):
    return sum(1 << (10*(base+i)+j) for i,j in cells if base+i < 2)

def options(token):
    # Lowercase o denotes the second O, drawn for lock 7.
    floors = (1,) if token in 'Jo' else (0,1)
    return sorted({0} | {project(c,h) for c in rotations(token.upper()) for h in floors})

SETS = {p:options(p) for p in 'IOSTZJo'}

def fill(free, pieces):
    if not pieces:
        if not free:
            yield {}
        return
    p = pieces[0]
    for m in SETS[p]:
        if m & free == m:
            for rest in fill(free ^ m, pieces[1:]):
                yield {p:m, **rest}

def main():
    assert tails('T',9) == {frozenset([(0,8),(0,9),(1,9)])}
    first = project(next(iter(tails('T',9))),0)
    print('projection counts', {k:len(v) for k,v in SETS.items()})
    total = 0
    for y,z in permutations('ISTJ',2):
        rest = ''.join(p for p in 'IOSTZJo' if p not in (y,z))
        possible = set()
        for b in tails(y,8):
            u = project(b,1)
            if first & u:
                continue
            # Once ordinary row 1 has cleared, any upper tail of y is
            # still present. A third ordinary clear exceeds the supply.
            residual = {(i-1,j) for i,j in b if i}
            if any(not (residual & c) for c in tails(z,9)):
                possible.add(u)
        covers = [c for u in sorted(possible) for c in fill(ALL^first^u,rest)]
        print(y+z, rest, sorted(m>>10 for m in possible), len(covers))
        for cover in covers:
            print('  ',{p:(v & 1023, v>>10) for p,v in cover.items()})
            assert (y,z)==('S','T') and cover['Z'] & 1023
            total+=1
    assert total==3
    # Check last scheduling obstruction directly. Track origins and
    # include the possibility of an unplayed final surplus piece.
    states={('T','')}
    for p in 'IOSTZJOZ':
        states={(carry,word+used) for old,word in states
                for carry,used in ((old,p),(p,old))}
    print('obstruction',len(states),'source words')
    assert all(not any(word.index('Z')<word.index('S')<i
                for i,p in enumerate(word) if p=='T')
                for _,word in states if 'Z' in word and 'S' in word)
    print('covers',total,'compatible schedules 0')

if __name__=='__main__':
    main()
