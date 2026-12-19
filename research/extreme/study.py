"""Launch from the frozen Git tree. Offline, with one public-only policy."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import gzip
import hashlib
import json
import os
import random
import resource
import secrets
import struct
import subprocess
import sys
import time

from calibrate import path_hash

BASE = '0bc5b2fda9371099ad3e431cfa0635020c4b6575'
GATES = [0, 3, 9, 15, 22, 32, 42, 54, 65, 76, 88, 100, 112]
PASS = len(GATES)
SHARD, PARTS, BATCHES = 8192, 16, 256
SIZE = SHARD * PARTS
AUDIT = [12] * 7 + [24] * 6
BUDGET = 6000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def draw(key, batch):
    return hashlib.shake_256(f'neon-sprint-v1/{batch}/'.encode() + bytes.fromhex(key)).digest(8*SIZE)


def cpu():
    return sum(r.ru_utime + r.ru_stime for r in
               map(resource.getrusage, [resource.RUSAGE_CHILDREN, resource.RUSAGE_SELF]))


def write(path, data):
    tmp = path.with_suffix('.part')
    tmp.write_bytes(data)
    tmp.replace(path)


def save(path, record):
    write(path, (json.dumps(record, sort_keys=True, indent=2) + '\n').encode())


def screen(job):
    offset, data = job
    raw = subprocess.check_output([release / 'examples/extreme'], input=data)
    stages, passed = raw[:SHARD], json.loads(raw[SHARD:])
    assert [i for i, _ in passed] == [i for i, s in enumerate(stages) if s == PASS]
    assert all(s <= PASS or s in (254, 255) for s in stages)
    return stages, [(offset + i, p) for i, p in passed]


def play(job):
    batch, index, seed, prefix, gate = job
    raw = subprocess.check_output([release / 'digkiwi-play', '--strategy', 'sprint',
                                   '--seed', str(seed), '--trace'])
    *moves, end = map(json.loads, raw.splitlines())
    assert end['seed'] == str(seed) and end['source'] == 'reject'
    assert end['strategy'] == 'sprint' and end['bound'] is end['limit'] is None
    assert end['status'] in ('finish', 'no_move', 'topout')
    if end['status'] == 'finish':
        assert end['cleared'] == 100 and end['pieces'] == len(moves)
    if prefix:
        assert prefix['route'] == path_hash(moves[:112])
        assert prefix['cleared'] == (100 - moves[112]['observation']['remaining']
                                     if len(moves) > 112 else end['cleared'])
    blob = gzip.compress(raw, mtime=0)
    write(out / f'{seed}.jsonl.gz', blob)
    return dict(end, batch=batch, index=index, gate=gate, prefix=prefix, sha256=sha(blob))


def seed_at(data, index):
    return struct.unpack_from('<Q', data, 8*index)[0]


def run_batch(pool, key, batch):
    started, before = time.monotonic(), cpu()
    data = draw(key, batch)
    parts = list(pool.map(screen, ((i, data[8*i:8*(i+SHARD)]) for i in range(0, SIZE, SHARD))))
    stages = b''.join(x for x, _ in parts)
    screened = cpu()
    jobs = [(batch, i, seed_at(data, i), p, PASS) for _, passed in parts for i, p in passed]
    games = list(pool.map(play, jobs))
    write(out / f'{batch:04}.bin.gz', gzip.compress(stages, compresslevel=4, mtime=0))
    return dict(batch=batch, sha256=sha(data), stages_sha256=sha(stages), games=games,
                counts=[stages.count(i) for i in range(PASS + 1)],
                topout=stages.count(254), no_move=stages.count(255),
                screen_cpu_s=screened-before, cpu_s=cpu()-before, wall_s=time.monotonic()-started)


def audit_jobs(key, stages):
    # Sample uniform ranks within each first-failure stratum, independent of play.
    rng = random.Random('audit-v1/' + key)
    jobs = []
    for gate, n in enumerate(AUDIT):
        count = stages.count(gate)
        ranks = sorted(rng.sample(range(count), min(count, n)))
        last, pos = -1, 0
        for b in range(len(stages)//SIZE):
            chunk = stages[b*SIZE:(b+1)*SIZE]
            size = chunk.count(gate)
            if ranks and ranks[0] < pos + size:
                data = draw(key, b)
                last = -1
                for index, stage in enumerate(chunk):
                    if stage != gate:
                        continue
                    last += 1
                    if last + pos == ranks[0]:
                        ranks.pop(0)
                        jobs.append((b, index, seed_at(data, index), None, gate))
                        if not ranks or ranks[0] >= pos + size:
                            break
            pos += size
            if not ranks:
                break
        assert not ranks
    return jobs


def main():
    assert __debug__
    subprocess.run(['git', 'diff', '--exit-code', BASE, '--', 'block-stacker',
                    'blockfish-engine/src/bin', 'models', 'Cargo.lock'], check=True)
    subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', 'blockfish-engine',
                    'research/extreme', 'Cargo.toml'], check=True)
    out.mkdir(parents=True, exist_ok=True)
    identity = dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                    base=BASE, batch=SIZE, max_batches=BATCHES, gates=GATES, budget=BUDGET,
                    rustc=subprocess.check_output(['rustc','-V'],text=True).strip(),
                    rustflags=os.environ.get('RUSTFLAGS',''),
                    binaries={p: sha((release/p).read_bytes()) for p in
                              ('examples/extreme', 'digkiwi-play', 'digkiwi-decide')})
    manifest = out / 'draw.json'
    if not manifest.exists():
        assert not list(out.iterdir())
        save(manifest, dict(identity, key=secrets.token_hex(32),
                            utc=datetime.now(timezone.utc).isoformat()))
    saved = json.loads(manifest.read_bytes())
    assert all(saved[k] == v for k,v in identity.items())
    key = saved['key']
    print(saved, flush=True)
    total, best, n = 0., 999, 0
    with ThreadPoolExecutor(4) as pool:
        for b in range(BATCHES):
            file = out / f'{b:04}.json'
            if not file.exists():
                save(file, run_batch(pool, key, b))
            record = json.loads(file.read_bytes())
            total += record['cpu_s']
            scores = [g['pieces'] for g in record['games'] if g['status']=='finish']
            best = min([best] + scores)
            n += len(scores)
            print(b, SIZE*(b+1), round(total,1), n, best, scores, flush=True)
            if best <= 159 or total >= BUDGET:
                break
        if not (out/'audit.json').exists():
            start, before = time.monotonic(), cpu()
            stages = b''.join(gzip.decompress((out/f'{i:04}.bin.gz').read_bytes()) for i in range(b+1))
            jobs = audit_jobs(key, stages)
            games = list(pool.map(play, jobs))
            save(out/'audit.json', dict(games=games, cpu_s=cpu()-before, wall_s=time.monotonic()-start))
            print('audited', len(games), flush=True)


if __name__ == '__main__':
    out, release = map(Path, sys.argv[1:])
    main()
