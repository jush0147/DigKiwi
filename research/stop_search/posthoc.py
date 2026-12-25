"""Exploratory only. Check a last-preparation necessary condition on reused data."""
import csv
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from evaluate import HERE, positions, rules, line, encode, parse


def build(tmp):
    original = HERE / 'prove.cpp'
    subprocess.run(['patch', '-o', tmp/'last.cpp', original, '-i', HERE/'last.patch'], check=True)
    # Profile recursive calls separately, including dead entries and terminal hits.
    src = original.read_text()
    src = src.replace('    Counters work;', '    Counters work; long long calls=0, late=0;')
    src = src.replace('        if(s.d==7)return', '''
        ++calls;
        late += s.t==9 && s.d==6;
        if(s.d==7)return''')
    src = src.replace('        auto w=e.work;', '''        cerr << e.calls << ' ' << e.late << endl;
        auto w=e.work;''')
    (tmp/'profile.cpp').write_text(src)
    for name in ['last', 'profile', 'prove']:
        cpp = original if name == 'prove' else tmp/(name+'.cpp')
        subprocess.run(['g++', '-std=c++20', '-O3', '-march=native', '-Wall', '-Wextra',
                        '-I', HERE, cpp, '-o', tmp/name], check=True)


def run(tmp, group, dst):
    folder = HERE / group
    obs = positions(folder)
    buf = encode([*rules(), *map(line, obs.values())])
    profile = subprocess.run([tmp/'profile', 'defer'], input=buf, capture_output=True,
                             check=True, text=True)
    calls = [list(map(int, s.split())) for s in profile.stderr.splitlines()]
    assert len(calls) == len(obs)
    # Compare the entire map of live root bounds with the archived full pass.
    idx = {k: j for j, k in enumerate(obs)}
    reference = { (idx[int(r['game']), int(r['locked'])], r['move']): (int(r['F']), int(r['R']))
                  for r in csv.DictReader((folder/'reference.csv').open()) }
    _, roots, _ = parse(subprocess.check_output([tmp/'last','full','dump'], input=buf, text=True))
    assert reference == {(j,a):v for j,rs in roots.items() for a,v in rs.items()}
    archived = [r for r in csv.DictReader((folder/'timing.csv').open())
                if r['pass']=='0' and r['mode']=='defer']
    assert [(int(r['game']), int(r['locked'])) for r in archived] == list(obs)
    paths = gzip.decompress((folder/'paths.gz').read_bytes()).decode()
    times = {'prove': [], 'last': []}
    counts = {}
    for rep in range(3):
        for name in (['prove', 'last'] if rep != 1 else ['last', 'prove']):
            cmd = [tmp/name, 'defer'] + (['dump'] if not rep else [])
            rows, _, proofs = parse(subprocess.check_output(cmd, input=buf, text=True))
            assert len(rows) == len(obs)
            if not rep:
                actual = encode([(i,t,w,*moves) for j,(i,t) in enumerate(obs)
                                 for w,moves in proofs[j].items()])
                assert actual == paths
                counts[name] = [r[1:] for r in rows]
            assert counts[name] == [r[1:] for r in rows]
            for r,a in zip(rows, archived):
                assert r[1:3] == (a['pick'],int(a['bits']))
                if name == 'prove':
                    assert r[3:5] == (int(a['states']),int(a['offers']))
            times[name].append([r[0] for r in rows])
    records = []
    for j,(i,t) in enumerate(obs):
        d = dict(game=i, locked=t, suffix_calls=calls[j][0], last_calls=calls[j][1])
        for name in times:
            d[name+'_states'],d[name+'_offers'] = counts[name][j][2:4]
            for rep,ns in enumerate(times[name]):
                d[f'{name}_ns{rep}'] = ns[j]
        records.append(d)
    with (dst/(group+'.csv')).open('w') as f:
        w = csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(records)
    print(group, len(obs), 'positions, matching decisions, paths and', len(reference), 'live roots')
    for name,v in times.items():
        ms = np.median(v,axis=0)/1e6
        print(name, 'total, p50, p95, p99, max (ms)', ms.sum(),
              np.percentile(ms,[50,95,99,100],method='inverted_cdf'),
              'states, offers', sum(r[name+'_states'] for r in records),sum(r[name+'_offers'] for r in records))
        for j in np.argsort(ms)[-2:]:
            print(list(obs)[j], ms[j], calls[j], counts[name][j][2:4])


if __name__=='__main__':
    dst = Path(sys.argv[1])
    dst.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        build(tmp)
        for group in ('results', 'blind'):
            run(tmp, group, dst)
