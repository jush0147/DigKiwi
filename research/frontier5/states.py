"""Recover public windows from the previous 64 paired games. No resampling."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'equal_time'))
from window import panels, ROOT, eligible, packet, rules, encode, check, table, dump, request, PIECES
import gzip, json, subprocess, csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

SRC=ROOT/'equal_time/blind'

def tapes(src=SRC):
    for i in range(64):
        rows=gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()
        yield i,[json.loads(r) for r in rows[:-1]]

def query(o,k=4):
    g=o['garbage_rows']
    assert g>=k and o['remaining']>=16
    holes=''.join(str((1023^r).bit_length()-1) for r in o['rows'][g-k:g][::-1])
    _,held,src,g,n,*cap=packet(o,5)
    return (holes,src,held,g,n,*cap)

def study(src=SRC):
    for i,tape in tapes(src):
        for t,r in enumerate(tape):
            o=r['observation']
            if not eligible(o,r['decision']):continue
            assert o['locked']==t
            ds=[o['remaining']-z['observation']['remaining'] for z in tape[t+1:t+6]]
            assert len(ds)==5
            actual=sum((min(4,a)-min(4,b))<<(4-k) for k,(a,b) in enumerate(zip(ds,[0]+ds)))
            yield i,t,actual,o,query(o)

def solve(build,queries,full=False,exe='schedule'):
    def job(batch):
        raw=subprocess.check_output([build/exe]+(['full'] if full else []),
            input=encode([*rules(),*batch]),text=True)
        return raw
    size=32
    with ThreadPoolExecutor(4) as pool:
        return ''.join(pool.map(job,(queries[i:i+size] for i in range(0,len(queries),size))))
