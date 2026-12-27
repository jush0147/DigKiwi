"""Recover one development root at each eligible height in each archived game."""
import sys
import json
import collections

sys.path.insert(0, '../exit_choice')
from source import info, words, dump, prefix, run
from history import games
from replay import pad


def sources():
    for name,game,trace in games():
        picked=set()
        for t,rec in enumerate(trace):
            obs=rec['observation']
            g=obs['garbage_rows']
            if g not in (3,4,5) or g in picked or not obs['hold'] or obs['remaining']<16:
                continue
            if any(obs['rows'][g+2:]):
                continue
            z=info(obs)
            seen=z['tape'][-(t%7):] if t%7 else ''
            assert len(set(seen))==len(seen)
            future=list(words(seen,g-3))
            # At most two I's through the penultimate lock, including the held piece.
            if max((z['hold']+z['tape']+w)[:g+3].count('I') for w in future)>2:
                continue
            z.update(id=[name,game,t],words=future,g=g)
            picked.add(g)
            yield z,trace


def read(file):
    with open('target/'+file) as f:
        yield from map(json.loads,f)


if __name__=='__main__':
    with open('target/input','w') as out:
        c=collections.Counter()
        for x,trace in sources():
            c[x['g']]+=1
            dump(out,x)
    print(c)
