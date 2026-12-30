"""compare.py RESULTS PREFIXES OUT     RESULTS: research/shortfall/results of 79bcca31 (#375). Without OUT it writes its 6,016 boards to PREFIXES; with it (the stderr of `ties file`) it compares every value with those of #375."""
import json, sys
R = sys.argv[1] + '/'; cover = json.load(open(R + 'cover.json'))['byPrefix']; order = json.load(open(R + 'order.json'))['byPrefix']; times = json.load(open(R + 'barriers.json')); ks = [k for k in cover if k]
if len(sys.argv) < 4: open(sys.argv[2], 'w').write('\n'.join(ks) + '\n'); sys.exit()
o = [list(map(int, l.split()[1:])) for l in open(sys.argv[3]) if len(l.split()) == 7]; assert len(o) == len(ks)
print(len(ks), 'boards; unlike #375: area or partition', sum(cover[k][1:3] != v[:2] for k, v in zip(ks, o)), ', with runs', sum(cover[k][3] != v[2] for k, v in zip(ks, o)), ', truth up to 4', sum(min(4, v[5]) != order[k] for k, v in zip(ks, o)))
print('the last bound against the partition with runs: higher on', sum(v[4] > v[2] for v in o), ', lower on', sum(v[4] < v[2] for v in o), '; against the static cover of #375: higher on', sum(v[4] > cover[k][4] for k, v in zip(ks, o)), ', lower on', sum(v[4] < cover[k][4] for k, v in zip(ks, o)))
w = [times[k][1] for k in ks]; print('of the ends of two locks that pass the test of #375, four or more are needed by: ' + ', '.join(f'{n} {sum(a for a, v in zip(w, o) if v[c] > 3)}' for c, n in enumerate(('area', 'partition', 'partition with runs', 'tied', 'tied with runs', 'truth'))) + f", static cover {sum(a for a, k in zip(w, ks) if cover[k][4] > 3)}")
