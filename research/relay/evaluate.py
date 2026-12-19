"""Reuse archived physics and the exact Ledge analysis for a two-policy draw."""
import argparse
import json
from pathlib import Path
import runpy
import sys

from draw import HERE, jobs, name, validate
from ledge import evaluate as base


def sessions(a, games, cap, budget, detail):
    # Same schedule for both policies. Bound at 161, no tactical abandon.
    hits = []
    for start in range(0,base.N,cap):
        ms = 180_000
        hit = False
        for game in games[start:start+cap]:
            if ms < 10000 + 100 * 1000 / 3.700:
                break
            ms -= 10000
            n = 0
            for move in game['moves']:
                if move[2]:
                    reason = 'bound'
                    ms = max(ms - 15,0)
                    break
                compute = (move[0] + move[8]) * base.SCALE / 1000 + 15
                ms -= 1000 / 3.700 + max(0,compute-budget)
                if ms < 0:
                    reason = 'time'
                    ms = 0
                    break
                if move[9] or 3+60.1*move[7]>=350:
                    reason = 'abort'
                    break
                n += 1
            else:
                reason = game['status']
                hit = reason == 'finish'
            detail.append(dict(arm=a,cap=cap,budget=budget,session=start//cap,i=game['i'],
                               locks=n,reason=reason,ms_left=round(ms,3),hit=int(hit)))
            if reason in ('time','abort','no_move','finish'):
                break
        hits.append(hit)
    return hits


def evaluate(command,folder,raw,follow):
    if command=='archive':
        validate(json.loads((folder/'draw.json').read_bytes())['seeds'])
        base.pack.audit(folder,raw=raw,follow=follow)
        if raw:
            cpu={name(i,a):float((raw/name(i,a)).with_suffix('.cpu').read_text()) for i,a in jobs()}
            (folder/'cpu.json').write_text(json.dumps(cpu,indent=2)+'\n')
    elif command=='extended':
        sys.argv=[sys.argv[0],str(folder)]
        runpy.run_path(str(base.TOOLS/'extended.py'),run_name='__main__')
    else:
        base.PAIRS=[('relay','wide')]
        # Both names are real policy identifiers in this study.
        base.wide=base.pack.archive.check
        base.sessions=sessions
        base.summarize(folder,json.loads((folder/'draw.json').read_bytes()))


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['archive','extended','report'])
    p.add_argument('folder',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument("--follow",action="store_true")
    evaluate(**vars(p.parse_args()))
