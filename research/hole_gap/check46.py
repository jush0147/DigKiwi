"""check46.py GAPBIN SHAPES HOLES_CSV  Compares three holes from an empty board with the census of #46 (3 or 4 locks)."""
import csv, subprocess, sys
mine = subprocess.run([sys.argv[1], sys.argv[2], '1', 'triples'], capture_output=True, text=True, check=True).stdout.split()
want = {r['holes']: (int(r['legal3']), int(r['legal4'])) for r in csv.DictReader(open(sys.argv[3]))}
got = {x.split(',')[0]: tuple(map(int, x.split(',')[1:])) for x in mine}
bad = [(h, want[h], got.get(h)) for h in want if want[h] != got.get(h)]
print(len(want), 'triples,', len(bad), 'differ', bad[:5])
