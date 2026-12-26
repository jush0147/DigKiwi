import json,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from evaluate import solve

roots=Path('target/roots').read_bytes().splitlines()
refs=list(map(json.loads,open('target/rows')))
selected=sorted({int(i) for i in open('subset.txt')} | {199,671})

def one(i):
    z=json.loads(subprocess.check_output(['target/release/second-hole','lazy'],input=roots[i]))
    a=solve(json.loads(roots[i]),z)
    assert a==refs[i],i
    return i,z['stats']['calls']

if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        for i,n in pool.map(one,selected):
            print(i,n,flush=True)
