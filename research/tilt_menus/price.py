"""Regenerate all blind menus. Only public, hypothetical route trees reach analyze()."""
from pathlib import Path
from records import games, emit
from menus import analyze
import sys, json, time

if __name__ == '__main__':
    times = []
    for i, end, obs, queries in games():
        for q in queries:
            z = json.loads(next(sys.stdin))
            assert z['i'] == i and z['t'] == q['t']
            start = time.perf_counter()
            a = analyze(z['items'])
            cost = 1000 * (time.perf_counter() - start)
            assert dict(zip(a['keys'], a['scores'])) == {m: v[6] for m, v in q['head']}
            meta = dict(i=i, t=q['t'])
            times.append(dict(**meta, pathsMs=z['elapsed'], solveMs=cost))
            print(json.dumps(dict(**meta, g=q['g'], unit=q['unit'], paths=z['paths'],
                                  entries=len(z['items']), **a), separators=(',', ':')))
    assert not sys.stdin.read().strip()
    emit(Path(sys.argv[1])/'bench.csv', times)
