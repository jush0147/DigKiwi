"""Verify recorded membership and play, without consulting a live server.

Run from the repo root. --release also replays the winning shard and the
winning game twice, once in reverse observation order with no simulator.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
from zipfile import ZipFile

from calibrate import path_hash
import replay
import study as s

FREEZE = '3b3728b2e70747ff916326f555af7c5292bc4308'
THRESHOLDS = [170, 165, 161, 159]
FLOORS = [1500,3200,6650,9950,13900,19850,25800,32700,39500,46200,53200,60300,67300]


class Archive:
    def __init__(self, path):
        self.path = path
        self.zip = ZipFile(path) if path.is_file() else None
        self.names = self.zip.namelist() if self.zip else [p.name for p in path.iterdir()]
        assert len(set(self.names)) == len(self.names)

    def read(self, name):
        return self.zip.read(name) if self.zip else (self.path / name).read_bytes()

    def obj(self, name):
        return json.loads(self.read(name))


def collisions(key, batches):
    import numpy as np
    old = json.loads(Path('research/flux/evidence/draw.json').read_bytes())['key']
    sample = np.empty(batches*s.SIZE + 262144 + 64 + 33554432 + 10000, dtype='<u8')
    index = 0

    def add(data):
        nonlocal index
        n = len(data)//8
        sample[index:index+n] = np.frombuffer(data, '<u8')
        index += n

    for b in range(batches):
        add(s.draw(key, b))
    add(hashlib.shake_256(b'neon-dev-01').digest(8 * 262144))
    add(replay.physics.draw(old, -1, 0, 64))
    for b in range(1024):
        for p in range(4):
            add(replay.physics.draw(old, b, p, 8192))
    # Two independent reference studies. Domain and keys archived at
    # 2aacb765, research/{paired_eval,convert_paired_eval}/draw.json.
    for tag, root in [
        (b'digkiwi-paired-4p-v1/', 'ff3bd3819c90f5132b70bc18b51d756932c54744ed5cbe32c6624649dcf19aba'),
        (b'digkiwi-paired-3p-convert-v1/', '5d65d7f7b179046bae005c47a243a21c440e14c10dcd97f5adbd9e6091f6bc1a')
    ]:
        add(hashlib.shake_256(tag + bytes.fromhex(root)).digest(8*5000))
    assert index == len(sample)
    sample.sort()
    assert not np.any(sample[1:] == sample[:-1])
    return index


def statistics_for(games):
    scores = [g['pieces'] for g in games if g['status']=='finish']
    return dict(n=len(games), finished=len(scores), best=min(scores, default=None),
                mean=statistics.mean(scores) if scores else None,
                median=statistics.median(scores) if scores else None,
                histogram=dict(sorted(Counter(scores).items())),
                hits={f'le{t}': sum(x <= t for x in scores) for t in THRESHOLDS})


def metrics(records):
    moves = records[:-1]
    times = sorted(m['wall_us'] for m in moves)
    inputs = [m['decision']['inputs'] for m in moves]
    tails = [len(k)-k.index('SD')-2 for k in inputs if 'SD' in k]
    first_excluded = next((m['observation']['locked'] for m in moves
                           if m['upper_161'] < m['observation']['remaining']), None)
    return dict(route=path_hash(moves), keys=sum(map(len, inputs)),
                first_excluded_161=first_excluded,
                holds=sum(k[0]=='Hold' for k in inputs), sonic_locks=len(tails),
                max_keys=max(map(len, inputs)), max_after_sd=max(tails, default=0),
                over250=sum(t>250000 for t in times),
                p50_us=times[(len(times)-1)//2], p95_us=times[(len(times)*95-1)//100],
                p99_us=times[(len(times)*99-1)//100], max_us=times[-1],
                **{f'd{t}': 100-moves[t]['observation']['remaining'] if len(moves)>t else 100
                   for t in (24,56,80,104,112,124,140,150,159,161)})


def check_game(archive, game):
    raw = archive.read(game['seed']+'.jsonl.gz')
    assert s.sha(raw) == game['sha256']
    records = replay.decode(raw)
    assert all(game[k] == v for k,v in records[-1].items())
    replay.check(records)
    if game['prefix'] is not None:
        prefix = game['prefix']
        assert game['gate'] == s.PASS and len(prefix['estimates']) == s.PASS
        assert all(v>=f for v,f in zip(prefix['estimates'], FLOORS))
        assert path_hash(records[:112]) == prefix['route']
        assert prefix['cleared'] == 100-records[112]['observation']['remaining']
    return metrics(records)


def check(archive, interim=False):
    manifest = archive.obj('draw.json')
    key = manifest['key']
    assert manifest['commit']==FREEZE and manifest['base']==s.BASE
    assert manifest['batch']==s.SIZE and manifest['gates']==s.GATES
    assert manifest['budget']==s.BUDGET and manifest['max_batches']==s.BATCHES
    n = sum(len(name)==9 and name[:4].isdigit() and name.endswith('.json')
            for name in archive.names)
    assert 1 <= n <= s.BATCHES
    stages = bytearray()
    games = []
    screen = total = wall = 0.
    stopped = False
    for b in range(n):
        assert not stopped
        raw = s.draw(key, b)
        info = archive.obj(f'{b:04}.json')
        assert info['batch']==b and info['sha256']==s.sha(raw)
        stage = gzip.decompress(archive.read(f'{b:04}.bin.gz'))
        assert len(stage)==s.SIZE and s.sha(stage)==info['stages_sha256']
        counts = [stage.count(i) for i in range(s.PASS+1)]
        assert info['counts']==counts
        assert info['topout']==stage.count(254) and info['no_move']==stage.count(255)
        assert sum(counts)+info['topout']+info['no_move']==s.SIZE
        assert [g['index'] for g in info['games']]==[i for i,t in enumerate(stage) if t==s.PASS]
        for g in info['games']:
            assert (g['batch'],g['gate'])==(b,s.PASS) and g['prefix']
            assert g['seed']==str(s.seed_at(raw,g['index']))
        stages.extend(stage)
        games.extend(info['games'])
        total += info['cpu_s']
        screen += info['screen_cpu_s']
        wall += info['wall_s']
        stopped = total>=s.BUDGET or any(g['pieces']<=159 and g['status']=='finish'
                                         for g in info['games'])
    rejects = []
    audit_cpu = audit_wall = 0.
    if not interim:
        assert n == s.BATCHES or stopped
        audit = archive.obj('audit.json')
        jobs = s.audit_jobs(key, stages)
        rejects = audit['games']
        assert [(g['batch'],g['index'],int(g['seed']),g['prefix'],g['gate'])
                for g in rejects]==jobs
        for b,i,_,_,gate in jobs:
            assert stages[b*s.SIZE+i]==gate
        audit_cpu, audit_wall = audit['cpu_s'], audit['wall_s']
        expected = {'draw.json', 'audit.json'}
        expected.update(f'{b:04}.{ext}' for b in range(n) for ext in ['json', 'bin.gz'])
        expected.update(g['seed']+'.jsonl.gz' for g in games+rejects)
        assert expected == set(archive.names)
    rows = [dict(batch=g['batch'], index=g['index'], seed=g['seed'], gate=g['gate'],
                 pieces=g['pieces'], **check_game(archive,g)) for g in games+rejects]
    best = min(rows, key=lambda r:r['pieces'])
    summary = dict(batches=n, openings=len(stages), counts=[stages.count(i) for i in range(s.PASS+1)],
                   topout=stages.count(254), no_move=stages.count(255),
                   screening=statistics_for(games), audit=statistics_for(rejects),
                   audit_by_gate=[statistics_for([g for g in rejects if g['gate']==i])
                                  for i in range(s.PASS)],
                   found=statistics_for(games+rejects), best=best,
                   locks=sum(g['pieces'] for g in rows), keys=sum(g['keys'] for g in rows),
                   screen_cpu_s=screen, runner_cpu_s=total-screen, main_cpu_s=total,
                   audit_cpu_s=audit_cpu, total_cpu_s=total+audit_cpu,
                   main_wall_s=wall, audit_wall_s=audit_wall,
                   main_per_million_s=total*1e6/len(stages),
                   per_million_s=(total+audit_cpu)*1e6/len(stages))
    return summary, rows


def fresh(archive, row, release):
    m = archive.obj('draw.json')
    s.release = release
    b, i, seed = row['batch'], row['index'], row['seed']
    data = s.draw(m['key'],b)
    offset = (i//s.SHARD)*s.SHARD
    stages, passed = s.screen((offset,data[8*offset:8*(offset+s.SHARD)]))
    assert stages==gzip.decompress(archive.read(f'{b:04}.bin.gz'))[offset:offset+s.SHARD]
    assert passed==[(g['index'],g['prefix']) for g in archive.obj(f'{b:04}.json')['games']
                    if offset <= g['index'] < offset+s.SHARD]
    records = replay.decode(archive.read(seed+'.jsonl.gz'))
    raw = subprocess.check_output([release/'digkiwi-play','--strategy','sprint',
                                   '--seed',seed,'--trace'])
    other = list(map(json.loads,raw.splitlines()))
    latency = [r.pop('wall_us') for r in other[:-1]]
    for r in records[:-1]:
        del r['wall_us']
    assert other == records
    # A fresh, stateless solver receives only public rows from the end back
    # to the opening. It does not have the seed or even a forward history.
    reversed_moves = records[-2::-1]
    requests = ''.join(json.dumps(r['observation'])+'\n' for r in reversed_moves)
    decisions = subprocess.check_output([release/'digkiwi-decide','--strategy','sprint'],
                                        input=requests.encode()).splitlines()
    assert list(map(json.loads,decisions))==[r['decision'] for r in reversed_moves]
    return dict(seed=seed, pieces=len(latency), shard=offset//s.SHARD, batch=b,
                shard_size=s.SHARD, different_fields_except_wall=0,
                reversed_decisions_matched=len(decisions), wall_us=latency,
                binaries={p:s.sha((release/p).read_bytes()) for p in m['binaries']})


def crosscheck(archive, rows, release, solver):
    """Rerun every saved gate outcome and the top games with a portable solver."""
    before = s.cpu()
    finals = [g for b in sorted({r['batch'] for r in rows})
              for g in archive.obj(f'{b:04}.json')['games']]
    # Change process history deliberately. A previous draw cannot influence
    # the gate, estimates or the route from a given public snapshot.
    reverse = rows[::-1]
    by_seed = {g['seed']:g['prefix'] for g in finals}

    def rescreen(group):
        data = b''.join(int(r['seed']).to_bytes(8, 'little') for r in group)
        raw = subprocess.check_output([release/'examples/extreme'], input=data)
        assert raw[:len(group)] == bytes(r['gate'] for r in group)
        assert json.loads(raw[len(group):]) == [
            [i, by_seed[r['seed']]] for i,r in enumerate(group) if r['gate']==s.PASS]

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(rescreen, (reverse[j::4] for j in range(4))))
    gate_cpu = s.cpu()-before
    top = min(r['pieces'] for r in rows)
    checked = {}
    for r in rows:
        if r['pieces'] > max(top,165):
            continue
        moves = replay.decode(archive.read(r['seed']+'.jsonl.gz'))[-2::-1]
        requests = ''.join(json.dumps(m['observation'])+'\n' for m in moves)
        answers = subprocess.check_output([solver,'--strategy','sprint'],
                                          input=requests.encode()).splitlines()
        assert list(map(json.loads,answers)) == [m['decision'] for m in moves]
        checked[r['seed']] = len(moves)
    return dict(prefix_matches=len(rows), prefix_cpu_s=gate_cpu,
                reverse_decisions=checked, solver_sha256=s.sha(solver.read_bytes()),
                total_cpu_s=s.cpu()-before)


def main():
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--release',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--portable',type=Path,
                        help='path to a simulator-free digkiwi-decide, requires --release')
    parser.add_argument('--unique',action='store_true',help='requires NumPy')
    args=parser.parse_args()
    if args.portable and not args.release:
        parser.error('--portable requires --release')
    archive=Archive(args.evidence)
    summary, rows=check(archive)
    print(json.dumps(summary, indent=2))
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
        s.save(args.out/'summary.json',summary)
        with (args.out/'games.csv').open('w',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=rows[0].keys(),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    if args.unique:
        size = collisions(archive.obj('draw.json')['key'], summary['batches'])
        print('Distinct seeds across study, development, both Flux draws and two paired studies', size)
    if args.release:
        before = s.cpu()
        result = fresh(archive,summary['best'],args.release)
        result['cpu_s'] = s.cpu()-before
        print('Fresh replay and reverse order matched',result['seed'],result['pieces'])
        if args.out:
            s.save(args.out/'recheck.json',result)
        if args.portable:
            extra = crosscheck(archive,rows,args.release,args.portable)
            print('All recorded gates matched and portable replays passed',extra)
            if args.out:
                s.save(args.out/'portable.json',extra)


if __name__=='__main__':
    main()
