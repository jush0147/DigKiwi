"""Compare two complete replays of the manifest, ignoring host timing."""
import argparse
import gzip
import json
from pathlib import Path
from zipfile import ZipFile
from draw import jobs,name


def compare(reference,replay):
    assert (reference/'draw.json').read_bytes()==(replay/'draw.json').read_bytes()
    locks=games=0
    with ZipFile(reference/'games.zip') as a,ZipFile(replay/'games.zip') as b:
        for i,arm in jobs():
            f=name(i,arm)
            def unpack(z):
                return map(json.loads,gzip.decompress(z.read(f)).splitlines())
            for j,(x,y) in enumerate(zip(unpack(a),unpack(b),strict=True)):
                if 'observation' in x:
                    x.pop('wall_us')
                    y.pop('wall_us')
                    locks+=int(x['decision']['action']=='play')
                assert x==y,(f,j)
            games+=1
    print(games,'games and',locks,'locks matched')


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('reference',type=Path)
    p.add_argument('replay',type=Path)
    compare(**vars(p.parse_args()))
