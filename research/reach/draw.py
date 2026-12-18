"""Assign all paired starts after the freeze. No screening or replacement."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from tail_value import draw as collector
from paired_diagnostics.corpus import check_fresh

N = 144
SIZES = {"pivot":N,"reach":N}
name,check = collector.name,collector.check


def jobs():
    for i in range(N):
        for arm in (list(SIZES) if i%2==0 else list(reversed(SIZES))):
            yield i,arm


def fresh(binary, dest):
    assert not dest.exists()
    assert not subprocess.check_output(["git","status","--porcelain"])
    freeze=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    seeds=[str(secrets.randbits(64)) for _ in range(N)]
    check_fresh(seeds)
    meta=dict(freeze=freeze,time=datetime.now(timezone.utc).isoformat(),
              binary_sha256=sha256(binary.read_bytes()).hexdigest(),sizes=SIZES,seeds=seeds)
    with dest.open("x") as f:
        f.write(json.dumps(meta,indent=2)+"\n")
    print(freeze,meta["time"],len(seeds))


if __name__=="__main__":
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary",type=Path)
    p.add_argument("draw",type=Path)
    p.add_argument("--collect",type=Path)
    p.add_argument("--resume",action="store_true")
    p.add_argument("--reproduce",action="store_true")
    args=p.parse_args()
    if args.collect is None:
        fresh(args.binary,args.draw)
    else:
        meta=json.loads(args.draw.read_bytes())
        check_fresh(meta["seeds"])
        assert meta["sizes"]==SIZES and len(meta["seeds"])==N
        if not args.reproduce:
            assert sha256(args.binary.read_bytes()).hexdigest()==meta["binary_sha256"]
        if args.resume:
            assert (args.collect/"draw.json").read_bytes()==args.draw.read_bytes()
        collector.N,collector.SIZES,collector.jobs=N,SIZES,jobs
        collector.main(args.binary,args.collect,None if args.resume else args.draw,args.resume)
