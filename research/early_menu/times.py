"""Offline batches only. Per-root Rust timers in microseconds, nearest-rank percentiles."""
import json,sys
from pathlib import Path

def report(path):
    columns=[list(map(int,line.split())) for line in open(path)]
    assert len(columns)==1842 and all(len(a)==3 for a in columns)
    for name,c in zip(('act','full','prune'),zip(*columns)):
        f=sorted(c)
        print(name,len(f),sum(f),[f[(len(f)*i-1)//100] for i in (50,90,95,99,100)])

if __name__=='__main__':
    if '--archived-reverse' in sys.argv:
        path=Path('evidence/reverse-us.txt')
    elif len(sys.argv)>1:
        groups=[[json.loads(s)[0] for s in open('target/'+m+('.reverse' if '--reverse' in sys.argv else '.solo'))] for m in ('act','full','prune')]
        path=Path(sys.argv[1])
        with path.open('w') as out:
            for row in zip(*groups,strict=True):print(*row,file=out)
    else:path=Path('evidence/root-us.txt')
    report(path)
