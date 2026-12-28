"""seeds.py RESULTS     The finished games of V2 Wide 48 Net whose results are known: 3,000 (give-up study), 3,024 (#284) and 6,048 (three players). Writes good.txt, all those within 175 pieces, and
some.txt, the first 1,000 openings of the give-up study, for the time a try takes. Lines: seed, pieces."""
import csv, glob, gzip, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, '..', '..', 'select_check'); A = {}
def order(f): return int(f.split('-')[-1].split('/')[0])
give = [(v[0], int(v[2])) for f in sorted(glob.glob(sys.argv[1] + '/giveup-*/games.csv'), key=order) for v in (l.split(',') for l in open(f))]
A['give-up'] = give; A['#284'] = [(str(j['seed']), j['pieces']) for j in map(json.loads, gzip.open(S + '/installed.jsonl.gz', 'rt'))]; A['three'] = [(r['seed'], int(r['net'])) for r in csv.DictReader(gzip.open(S + '/three.csv.gz', 'rt'))]
every = dict(x for v in A.values() for x in v); assert len(every) == sum(map(len, A.values()))
good = sorted((s, n) for s, n in every.items() if n <= 175)
for name, L in (('good', good), ('some', give[:1000])): open(f'{H}/{name}.txt', 'w').write(''.join(f'{s},{n}\n' for s, n in L))
print({k: len(v) for k, v in A.items()}, 'within ' + ', '.join(f'{t}: {sum(n <= t for n in every.values())}' for t in (175, 172, 170, 167, 165)))
