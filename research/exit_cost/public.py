"""Read frozen games. Only the public tuple in packet() is sent to the cost solver."""
import csv, gzip, json, sys
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / 'branching'
sys.path.insert(1, str(ARCHIVE))
from forms import forms, PIECES

def games():
    with (ARCHIVE/'results/interventions.csv').open() as f, ZipFile(ARCHIVE/'results/games.zip') as z:
        for r in csv.DictReader(f):
            i, t = int(r['i']), int(r['t'])
            for a in ('wide', 'branch'):
                log = gzip.decompress(z.read(f'{i:03}-{a}.jsonl.gz')).splitlines()
                g = [json.loads(x)['observation'] for x in log[:-1]]
                j, k = [int(r[f'{a[0]}_cost{d}']) for d in (6,7)]
                assert g[t]['locked']==t and g[t]['remaining'] - g[t+j]['remaining']==6
                assert g[t+j-1]['remaining']-g[t+j]['remaining']==1
                assert g[t+j]['remaining']==g[t+k-1]['remaining']==g[t+k]['remaining']+1
                yield i, a, t, j, k, g

def packet(o):
    q = o['hold'] + o['current'] + ''.join(o['next'])
    assert len(q)==7
    g = o['garbage_rows']
    assert g>=1
    hole = 1023 ^ o['rows'][g-1]
    assert hole.bit_count()==1
    cap = o['rows'][g:g+6]
    assert all(0<=r<1023 for r in cap)
    return q, hole.bit_length()-1, *cap

def encode(items):
    return ''.join(' '.join(map(str,row))+'\n' for row in items)

if __name__=='__main__':
    print(encode(forms()),end='')
    for i,a,t,j,k,g in games():
        print(*packet(g[t+j]))
