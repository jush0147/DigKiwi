"""Reuse the registered Wide protocol with a separate, smaller manifest."""
import argparse
import json
from pathlib import Path
import draw

draw.N=48
draw.SIZES={'wide':draw.N}
original=draw.validate


def validate(seeds):
    original(seeds)
    assert len(set(seeds))==draw.N
    first=json.loads((draw.HERE/'results/draw.json').read_bytes())
    assert set(first['seeds']).isdisjoint(seeds)


draw.validate=validate
from check import evaluate


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['draw','play','archive','extended'])
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--reproduce',action='store_true')
    p.add_argument('--follow',action='store_true')
    a=p.parse_args()
    if a.command in ('draw','play'):
        assert a.binary and (a.command=='draw')==(a.raw is None)
        draw.run(a.folder,a.binary,a.raw,a.reproduce)
    else:
        evaluate(a.command,a.folder,a.raw,a.follow)
