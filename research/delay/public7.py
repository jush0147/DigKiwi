"""Public prefix only. No actual suffix or seed in the solver's input."""
from pathlib import Path
import sys,gzip,json,csv,subprocess
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'after_five'))
from input8 import words,PIECES,encode,query,check,rules,dump,table
from states import tapes,eligible
OLD=ROOT/'frontier5/blind'

def request(o,d,want=0,limit=0):
    holes,_,held,g,n,*cap=query(o,min(5,o["garbage_rows"]))
    src=o['current']+''.join(o['next'])
    mask=sum(1<<PIECES.index(v) for v in set(s[0] for s in words(o)))
    return (want,limit,holes,src,held,mask,g,n,*cap,PIECES.index(d['piece']),d['rotation'],d['column'],d['row']-g)

def active(o,d):
    return eligible(o,d) and o['garbage_rows']>=5

def visits(tape):
    for r in tape:
        o,d=r['observation'],r['decision']
        if active(o,d):yield o,d

def solve(build,pairs,flags=()):
    blob=encode([*rules(),*(request(*pair) for pair in pairs)])
    return subprocess.check_output([build/'action',*flags],text=True,input=blob)

def census(build,dst):
    dst.mkdir(exist_ok=True,parents=True)
    def one(item):
        i,tape=item
        pairs=list(visits(tape))
        raw=solve(build,pairs)
        assert len(raw.split('@\n'))==len(pairs)+1
        dump(dst/f'{i:02}.gz',raw.encode())
    with ThreadPoolExecutor(4) as pool:list(pool.map(one,tapes(OLD)))
if __name__=='__main__':census(*map(Path,sys.argv[1:]))
