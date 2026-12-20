"""Run a deterministic CPU panel, preserving input order regardless of job count."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import check_output
import csv
import json
import os
import sys

OUT = Path(sys.argv[1])
BIN = os.getenv('SOLVER', 'target/solver')
N = int(os.getenv('JOBS', '3'))
HEADER = ('seed','d','locks','before','kept','after')


def run(pair):
    mode, line = pair
    return check_output([BIN, OUT/'routes.txt',mode],text=True,input=line+'\n')


def panel(pool,mode,lines,name=None):
    path = OUT/((name or mode)+'.csv')
    with path.open('w') as f:
        print(*HEADER,sep=',',file=f)
        for result in pool.map(run,[(mode,line) for line in lines]):
            f.write(result)
            f.flush()
    print(mode,len(lines),flush=True)
    with path.open() as f:
        return {(r['seed'],int(r['d'])):int(r['locks']) for r in csv.DictReader(f)}


if __name__=='__main__':
    lines = (OUT/'streams.txt').read_text().splitlines()
    for stem in ['best100','alternating100']:
        with open('../cheese_extremum/evidence/'+stem+'.jsonl') as f:
            w = json.loads(next(f))
        lines.append(' '.join((stem,''.join(w['bags']),w['holes'])))
    j = json.loads(Path('data/junction.json').read_text())
    lines.append(' '.join(('junction',''.join(j['bags']),j['holes'])))
    with ThreadPoolExecutor(N) as pool:
        free = panel(pool,'free',lines)
        terminal = panel(pool,'terminal',lines)
        area = panel(pool,'area',lines)
        assert all(free[k]<=terminal[k]<=area[k] for k in area)
        reach = panel(pool,'reach',lines)
        assert all(area[k]<=reach[k]<400 for k in area)
        small = []
        for line in lines:
            seed,src,word = line.split()
            length = 12
            cap = reach[seed,length]+2
            small.append(' '.join((seed,src[:cap+1],word[:length])))
        pair = panel(pool,'pair',small)
        assert all(reach[k]<=pair[k] for k in pair)
        extra = (OUT/'extra.txt').read_text().splitlines()
        assert [s.split()[0] for s in extra]==list(map(str,range(64)))
        panel(pool,'area',extra,'extra')
