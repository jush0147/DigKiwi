"""Matched public spawns on the Windows V2 fixtures. Linux RPC, no browser."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'relay'))
import timing

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--cache',type=Path)
    timing.ARMS=('wide','carry')
    timing.run(**vars(p.parse_args()))
