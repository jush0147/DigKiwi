"""Decode a public opening using the first six draws and top three holes."""
from itertools import permutations
from pathlib import Path
import lzma
import sys

KINDS = 'IJLOSTZ'
BAGS = [''.join(s) for s in permutations(KINDS) if ''.join(s[:2]) not in ('SZ','ZS')]
WORDS = [100*a+10*b+c for a in range(10) for b in range(10) for c in range(10)
         if a!=b and b!=c]


def lookup(word, bag):
    if len(bag)==6 and len(set(bag))==6:
        bag += ''.join(p for p in KINDS if p not in bag)
    i = WORDS.index(int(word))*4800+BAGS.index(bag)
    with lzma.open(Path(__file__).parent/'data'/'witnesses.xz','rb') as f:
        for _ in range(i):
            f.readline()
        u,hard,g,v,sonic = f.readline().decode().split()
    print(f'{word} {bag}  Ground={g}  Legal={v}  Straight={u}  (7 means >=7)')
    if v=='7':
        return
    # In the first bag every piece is distinct. Recover Hold keys
    # from the requested sequence of locked types.
    todo = iter(bag)
    active,hold = next(todo),None
    names = {'l':'Left','r':'Right','d':'SD','2':'Rot180','>':'CW','<':'CCW','!':'HD'}
    for step in (hard if u==v else sonic).rstrip('!').split('!'):
        actions = []
        if active!=step[0]:
            actions.append('Hold')
            active,hold = hold or next(todo),active
        assert active==step[0]
        print(active,*actions,*(names[x] for x in step[1:]),'HD')
        active = next(todo,None)


if __name__=='__main__':
    lookup(*sys.argv[1:])
