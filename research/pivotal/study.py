"""Use the frozen sampling plan with the preceding study's unchanged archive tools."""
import argparse
from pathlib import Path
import runpy
import sys

# Import this study's draw first. The reporting utilities import "draw" to
# obtain names, assignments and sizes. Leave the old scripts untouched.
import draw
TOOLS = draw.HERE.parent / "tail_value"
sys.path.append(str(TOOLS))


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["archive","extended","check","fixtures","report"])
    parser.add_argument("folder",type=Path)
    parser.add_argument("--raw",type=Path)
    parser.add_argument("--compare",type=Path)
    parser.add_argument("--bins",type=Path)
    parser.add_argument("--follow",action="store_true")
    args=parser.parse_args()
    if args.command=="archive":
        import pack
        assert pack.SIZES==draw.SIZES and pack.N==180
        pack.audit(args.folder,raw=args.raw,compare=args.compare,follow=args.follow)
    elif args.command=="extended":
        import pack
        sys.argv=[sys.argv[0],str(args.folder)]
        runpy.run_path(str(TOOLS/"extended.py"),run_name="__main__")
    elif args.command=="report":
        import analyze,exposure
        assert analyze.SIZES==draw.SIZES==exposure.SIZES
        analyze.run(args.folder)
        exposure.run(args.folder)
    else:
        import verify
        assert verify.SIZES==draw.SIZES
        if args.command=="fixtures":
            verify.fixtures(args.folder,args.bins.resolve())
        else:
            verify.verify(args.folder,args.bins.resolve(),args.raw)
