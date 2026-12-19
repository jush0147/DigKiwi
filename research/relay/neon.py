"""Retrospective paired milestones. No trial data used here."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess

DEV = Path(__file__).resolve().parent / 'development'
SOURCE = '2aacb7658b2fa00a87fa2a012fbad7f2eb87c980:research/convert_paired_eval/'


def seeds():
    meta = json.loads((DEV / 'neon.json').read_bytes())
    raw = hashlib.shake_256(b'digkiwi-paired-3p-convert-v1/' +
                           bytes.fromhex(meta['key'])).digest(40000)
    ids = list(map(str, struct.unpack('<5000Q', raw)))
    assert len(set(ids)) == 5000
    assert hashlib.sha256(''.join(i+'\n' for i in ids).encode()).hexdigest() == meta['seeds_sha256']
    return ids


def milestones():
    blob = subprocess.check_output(['git','show',SOURCE+'results/games_15000.csv.gz'])
    assert hashlib.sha256(blob).hexdigest() == '7be75921311c4788adde551ece59c4b4519edca5c5f192520921ed0c1649940d'
    data = list(csv.DictReader(gzip.decompress(blob).decode().splitlines()))
    arms = ['wide_v0', 'wide_v2', 'convert']
    assert [(r['seed'],r['strategy']) for r in data] == [(s,a) for s in seeds() for a in arms]
    milestones = {}
    for a in arms:
        rows = [r for r in data if r['strategy'] == a]
        tests = {f'D{t}>={k}':{r['seed'] for r in rows if int(r[f'digs_at_{t}'] or 0)>=k}
                 for t,ks in [(100,[57,58,59,60]),(140,[80,81,82,83]),(161,[90,92,94,96])] for k in ks}
        tests.update({f'P<={p}':{r['seed'] for r in rows if r['status']=='finish' and int(r['pieces'])<=p}
                      for p in (175,170,165,161)})
        milestones[a] = tests
    out = {a:{k:{u:len(v & members) for u,members in tests.items()} for k,v in tests.items()}
           for a,tests in milestones.items()}
    for b,a in zip(arms,arms[1:]):
        out[a+'_vs_'+b] = {}
        for k,x in milestones[a].items():
            y = milestones[b][k]
            out[a+'_vs_'+b][k] = dict(only=len(x-y),both=len(x&y),lost=len(y-x))
    (DEV/'milestones.json').write_text(json.dumps(out,indent=2)+'\n')
    for a in arms[1:]:
        for k in ('D100>=58','D100>=60','D140>=81','D140>=82','D161>=94'):
            print(a,k,[out[a][k][t] for t in (k,'D140>=82','D161>=94','P<=170','P<=175')])
    print(out['convert_vs_wide_v2'])


if __name__ == '__main__':
    milestones()
