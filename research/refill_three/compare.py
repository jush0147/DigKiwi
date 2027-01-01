"""Compare every successor and route, with the two distinct BFS counts reported."""
from certificate import read

for tag in ('','alt-'):
    x,=read(tag+'compact')
    y,=read(tag+'scalar')
    print(tag+'closures',x[-1].pop('closures'),y[-1].pop('closures'))
    assert x==y
