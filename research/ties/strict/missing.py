"""missing.py FILE PART PARTS DONE..     The games of FILE that no result file has, every PARTS-th from PART on."""
import sys, glob
have = {l.split(',')[0] for f in sys.argv[4:] for l in open(f)}; rest = [l for l in open(sys.argv[1]) if l.split()[0] not in have]
sys.stdout.write(''.join(rest[int(sys.argv[2])::int(sys.argv[3])]))
