"""Paired development runs and a V2 Wide route check, excluded from formal sampling."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import resource
import struct
import subprocess
import sys

def path_hash(moves):
    h = 0xcbf29ce484222325
    codes = dict(zip('Left Right CW CCW Rot180 SD HD Hold'.split(), b'LRCW2SHO'))
    for m in moves:
        for c in [codes[k] for k in m['decision']['inputs']] + [10]:
            h = ((h ^ c) * 0x100000001b3) % (1 << 64)
    return f'{h:016x}'


def play(job):
    strategy, seed = job
    raw = subprocess.check_output([sys.argv[1], '--strategy', strategy,
                                   '--seed', str(seed), '--trace'])
    *moves, end = map(json.loads, raw.splitlines())
    assert end['source'] == 'reject'
    return dict(end, route=path_hash(moves), us=sum(m['wall_us'] for m in moves),
                d=[100 - moves[i]['observation']['remaining'] if i < len(moves)
                   else end['cleared'] for i in (24, 56, 100, 140, 161)])


if __name__ == '__main__':
    ref = play(('wide', 13561664937333871548))
    assert ref['pieces'] == 165 and ref['route'] == '01b08252a7e37e1d'
    raw = hashlib.shake_256(b'neon-dev-01').digest(8 * 16)
    with ThreadPoolExecutor(4) as pool:
        games = list(pool.map(play, [(s, k) for k in struct.unpack('<16Q', raw)
                                    for s in ('wide', 'sprint')]))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(reference=ref, games=games,
                          cpu_s=usage.ru_utime + usage.ru_stime), indent=2))
