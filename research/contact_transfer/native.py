"""Verify both lock sets per observed top hole with the project engine."""
import json
import subprocess
from cases import read, P, trim, dump


def invoke(name, rows, *args):
    data = ''.join(json.dumps(r)+'\n' for r in rows)
    return map(json.loads, subprocess.run(
        ['target/release/'+name, *args], text=True, input=data,
        stdout=subprocess.PIPE, check=True).stdout.splitlines())


def query(b, g, x, p, first):
    return [b, [(x+i) % 10 for i in range(g)], p, first]


def rows():
    with open('target/results') as data:
        for i, r in enumerate(read('input')):
            b, g, h = trim(r['b']), r['g'], list(map(int, r['holes']))
            assert g == len(h) and len(b) <= 2
            for p in P:
                _, out = json.loads(next(data))
                for a in (False, True):
                    expected = sorted((int(d), v) for d, v, *m in out if m[a] >> h[0] & 1)
                    yield [i, p, a], [b, h, p, a], expected


if __name__ == '__main__':
    items = list(rows())
    count = 0
    with open('target/native', 'w') as out:
        for (tag, _, expect), result in zip(items, invoke('native', (r[1] for r in items)), strict=True):
            assert sorted((d, v) for d, v in result) == expect, tag
            count += len(result)
            dump(out, [tag, result])
    print('Native lock tables checked', len(items), 'outcomes', count)
