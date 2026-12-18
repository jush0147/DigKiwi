"""New assignments. Reuse the 175-lock trace schema and OS-draw collector."""
from pathlib import Path
import argparse
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from tail_value import draw as collector

SIZES = {"kite":180, "wide":180, "pivot":180, "surge":90, "blend":90, "haste":90}
N = max(SIZES.values())
name,check = collector.name,collector.check


def jobs():
    for i in range(90):
        for j in (i,i+90):
            for a,n in SIZES.items():
                if j<n:
                    yield j,a


if __name__ == "__main__":
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary",type=Path)
    p.add_argument("folder",type=Path)
    p.add_argument("--draw",type=Path)
    p.add_argument("--resume",action="store_true")
    collector.N,collector.SIZES,collector.jobs=N,SIZES,jobs
    collector.main(**vars(p.parse_args()))
