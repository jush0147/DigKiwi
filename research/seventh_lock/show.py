"""Decode either policy from a public opening. Optional v is used after reveal."""
from argparse import ArgumentParser
from pathlib import Path
from inputs import KINDS, BAGS

NAMES = {'l':'Left', 'r':'Right', '>':'CW', '<':'CCW', '2':'Rot180',
         'd':'SD', '!':'HD'}


def decode(bag, v, moves):
    # Only first eight draws are needed. On lock eight the actual current
    # might be draw nine, in which case simply Hold even for equal kinds.
    tape = iter(bag + (v or ''))
    active, held = next(tape), None
    for i, token in enumerate(moves.split('!')[:-1], 1):
        p = token[0]
        keys = []
        if active != p:
            keys.append('Hold')
            active, held = held or next(tape), active
        assert active == p
        print(i, p, *keys, *(NAMES[k] for k in token[1:]), 'HD')
        active = next(tape, None)


def main():
    arg = ArgumentParser(description=__doc__)
    arg.add_argument('holes')
    arg.add_argument('six', help='Current + Next-5')
    arg.add_argument('v', nargs='?', choices=list(KINDS), help='source 8, once visible')
    arg.add_argument('--late', action='store_true', help='optimize seven only')
    a = arg.parse_args()
    bag = a.six + ''.join(p for p in KINDS if p not in a.six)
    if len(a.six)!=6 or bag not in BAGS or len(a.holes)!=3 or not a.holes.isascii() or not a.holes.isdigit() or any(x==y for x,y in zip(a.holes,a.holes[1:])):
        arg.error('expected a valid triple and six distinct standard first-bag draws')
    with (Path(__file__).parent/'data/routes.txt').open() as f:
        row = next((s.split() for s in f if s.startswith(f'{a.holes} {bag} ')),None)
    if row is None:
        print('At most six. Use ../three_digs/lookup.py for the original certificate.')
        return
    mask = int(row[2])
    available = ''.join(v for i,v in enumerate(KINDS) if mask>>i&1)
    print(a.holes, bag, 'seven types', available or '-', 'safe seven count', row[3])
    if mask==127:
        moves=row[4]
    elif a.late:
        if not mask or (a.v and a.v not in available):
            print('No seven. This policy has no eight-lock guarantee.')
            return
        tokens=row[4].split('!')[:-1]
        moves=''.join(t+'!' for t in tokens[:6] + [t for t in tokens[6:] if t[0]==a.v])
    elif a.v:
        moves=row[5+KINDS.index(a.v)]
    else:
        k=1 if row[5][0]==bag[1] else 2
        moves=''.join(t+'!' for t in row[5].split('!')[:k])
    decode(bag,a.v,moves)
    if mask!=127 and not a.v:
        print('Branch on source 8 after this prefix.')


if __name__=='__main__':
    main()
