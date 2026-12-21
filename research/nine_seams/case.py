"""Inspect one public decision and the archived bounds, without rerunning search."""
import argparse
import csv
import lzma
from pathlib import Path

DATA=Path(__file__).parent/'data'
args=argparse.ArgumentParser(description=__doc__)
args.add_argument('group', choices=('public','extended'))
args.add_argument('index', type=int)
q=args.parse_args()


def read(suffix):
    with lzma.open(DATA/(q.group+suffix+'.xz'),'rt') as f:
        for row in f:
            x=row.split()
            if int(x[0])==q.index:
                yield x[1:]


def decode(s):
    keys={'H':'Hold','>':'CW','<':'CCW','2':'Rot180','l':'Left','r':'Right','d':'SD','!':'HD'}
    return ' '.join(keys[c] for c in s) if s!='-' else '-'


entry=next(read(''),None)
if entry is None:
    args.error('index not in data')
r,g,h,q6,*board=entry
print('remaining',r,'garbage',g,'hold',h,'current+Next5',q6)
for i,x in reversed(list(enumerate(map(int,board)))):
    if x:print(f'{i:2}', ''.join(('#' if i>=int(g) else 'G') if x>>c&1 else '.' for c in range(10)))
for a,cmd,p2,t2,p3,t3 in read('.paths'):
    label=f'first dig after {-int(a)} setups' if int(a)<0 else f'immediate {a} {cmd}'
    lo=min(6,int(t3))
    hi=p3.count('!') or 6
    print(label,'   T3 capped at 6',f'[{lo},{hi}]','   route',decode(p3))
# Print labels only after listing all public actions.
with (DATA/('extended.csv' if q.group=='extended' else 'natural.csv')).open() as f:
    a=next(row for row in csv.DictReader(f) if int(row['id'])==q.index)
    print('historical label',a)
