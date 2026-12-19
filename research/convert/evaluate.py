"""Reuse archived physics and the exact Ledge analysis for a two-policy draw."""
import argparse
import json
from pathlib import Path
import runpy
import sys

from draw import HERE, jobs, name, validate
from ledge import evaluate as base


def evaluate(command,folder,raw):
    if command=='archive':
        validate(json.loads((folder/'draw.json').read_bytes())['seeds'])
        base.pack.audit(folder,raw=raw)
        if raw:
            cpu={name(i,a):float((raw/name(i,a)).with_suffix('.cpu').read_text()) for i,a in jobs()}
            (folder/'cpu.json').write_text(json.dumps(cpu,indent=2)+'\n')
    elif command=='extended':
        sys.argv=[sys.argv[0],str(folder)]
        runpy.run_path(str(base.TOOLS/'extended.py'),run_name='__main__')
    else:
        base.PAIRS=[('convert','wide')]
        # Both names are real policy identifiers in this study.
        base.wide=base.pack.archive.check
        base.summarize(folder,json.loads((folder/'draw.json').read_bytes()))


if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['archive','extended','report'])
    p.add_argument('folder',type=Path)
    p.add_argument('--raw',type=Path)
    evaluate(**vars(p.parse_args()))
