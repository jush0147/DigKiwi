"""Public roots from the two archived decision ledgers."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'deadline_cost'))
from public10 import *
from functools import lru_cache
from fractions import Fraction as F

def cap(o):
    g=o['garbage_rows']
    c=o['rows'][g:]
    while c and not c[-1]:c.pop()
    return c

def holes(o):
    return ''.join(str((1023^r).bit_length()-1) for r in o['rows'][:o['garbage_rows']][::-1])

@lru_cache(None)
def read(panel,i):
    f=ROOT/('delay' if panel=='dev' else 'deadline_cost')/'blind'
    base=[json.loads(line) for line in gzip.decompress((f/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[:-1]]
    ev=json.loads(gzip.decompress((f/f'{i:02}.json.gz').read_bytes()))
    return base,ev

def cases():
    for panel in ['dev','blind']:
        for e in csv.DictReader((ROOT/'deadline_cost'/panel/'ledger.csv').open()):
            j=int(e['lock'])
            if j<5 or not F(e['loss']):continue
            assert (F(e['V']),F(e['Q']))==(1,0)
            i=int(e['i'])
            base,ev=read(panel,i)
            t=ev['first']['t']
            wide=[[r['observation'],r['decision']['inputs']] for r in base[t:]]
            tr=wide if e['arm']=='wide' else ev['single']['trace']
            n=7-(tr[0][0]['remaining']-tr[j-1][0]['remaining'])
            r=11-j
            o=tr[j-1][0]
            assert 1<=n<=r<=6 and n<=len(holes(o))
            yield dict(panel=panel,i=i,arm=e['arm'],picked=int(e['picked']),j=j,r=r,n=n,t=t+j-1), tr[j-1:]

if __name__=='__main__':
    c=list(cases())
    print('cases',len(c),Counter((e['r'],e['n']) for e,_ in c))
    for e,tr in c:
        if e['picked']:
            o=tr[0][0]
            print(e['panel'][0],e['i'],e['j'],e['n'],holes(o),o['current']+''.join(o['next']),o['hold'],cap(o),
             [o['remaining']-x['remaining'] for x,k in tr[1:8]], [x['garbage_rows'] for x,k in tr[:8]])
