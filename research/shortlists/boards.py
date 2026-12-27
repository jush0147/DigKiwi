"""Public windows on complete Wide tapes. Keep starts and decisions separate."""
from pathlib import Path
import sys, time
SHORT=Path(__file__).resolve().parent
sys.path.insert(0,str(SHORT.parent/'rejoin'))
from cases import *
from itertools import combinations
def code(seq):
    p,q=map(PIECES.index,seq)
    return 1<<(p*7+q)
def letters(j):
    return PIECES[j//7]+PIECES[j%7]
def indices(v):
    while v:
        z=v&-v
        yield z.bit_length()-1
        v-=z

def windows(i,rows):
    for t,r in enumerate(rows):
        o=r['observation']
        if t<6 or o['remaining']<20 or o['garbage_rows']<4 or not o['hold']:continue
        prev=rows[t-2]['observation']
        if not prev['hold']:continue
        q=o['current']+''.join(o['next'])
        assert q[:4]==''.join(prev['next'][1:]) and o['locked']==t
        mask=sum(code(z) for z in suffix(pool(prev),2))
        assert code(q[-2:])&mask
        a=cap(o)
        yield i,t,(holes(o)[:4],q,o['hold'],mask,o['garbage_rows'],len(a),*a)

def unpack(line):
    left,right=line.split(' | ')
    nodes,lo,hi=map(int,right.split())
    m={}
    for z in left.split()[1:]:
        name,b=z.split('=')
        assert name not in m
        m[name]=int(b.split('/')[0])
    return m,nodes,lo,hi

def inputs(src,n):
    for i in range(n):
        rows=[json.loads(z) for z in gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[:-1]]
        yield from windows(i,rows)

def batch(build,items,args=()):
    ruleset=list(rules())
    def compute(part):
        return subprocess.check_output([build/'cover',*args],input=encode([*ruleset,*[e[-1] for e in part]]),text=True)
    with ThreadPoolExecutor(4) as pool:
        for block in pool.map(compute,(items[i:i+128] for i in range(0,len(items),128))):
            yield from block.splitlines()
