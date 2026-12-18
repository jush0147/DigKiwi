"""Use the earlier trace validator, contact guard, Glide and budget model unchanged."""
import argparse
from pathlib import Path
import runpy
import sys

import draw
TOOLS = draw.HERE.parent / "tail_value"
sys.path.append(str(TOOLS))

if __name__ == "__main__":
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["archive","extended","report","check","fixtures"])
    p.add_argument("folder",type=Path)
    p.add_argument("--raw",type=Path)
    p.add_argument("--bins",type=Path)
    p.add_argument("--follow",action="store_true")
    args=p.parse_args()
    import pack
    assert pack.SIZES==draw.SIZES and pack.N==144
    if args.command=="archive":
        pack.audit(args.folder,raw=args.raw,follow=args.follow)
    elif args.command=="extended":
        sys.argv=[sys.argv[0],str(args.folder)]
        runpy.run_path(str(TOOLS/"extended.py"),run_name="__main__")
    elif args.command=="report":
        from comparison import run
        run(args.folder,args.bins)
    else:
        from tail_value import verify
        if args.command=="fixtures":
            verify.fixtures(args.folder,args.bins.resolve())
        else:
            verify.verify(args.folder,args.bins.resolve(),args.raw)
