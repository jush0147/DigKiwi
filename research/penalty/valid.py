"""valid.py v-WIDTH.csv  New table minus old, on new seeds. Rows: seed,pay,rank,seed,locks,fair,fair under old,fair under new,boards,seconds."""
import sys, collections, numpy as np
R = collections.defaultdict(dict)
for l in open(sys.argv[1]): v = l.strip().split(','); R[v[0]][v[1], v[2]] = [int(v[4])] + list(map(float, v[5:8]))
K = [k for k in sorted(R) if len(R[k]) == 4]; rng = np.random.default_rng(1); B = rng.integers(0, len(K), (10000, len(K)))
def say(t, o, n): d = n - o; print(f'{t:28} old {o.mean():.2f} new {n.mean():.2f} diff {d.mean():+.2f} [%+.2f, %+.2f]' % tuple(np.percentile(d[B].mean(1), [2.5, 97.5])))
print(len(K), 'seeds')
say('own ranking only', np.array([R[k]['old', 'old'][1] for k in K]), np.array([R[k]['new', 'new'][1] for k in K]))
say('cheaper of both rankings', np.array([min(R[k]['old', r][1] for r in ('old', 'new')) for k in K]), np.array([min(R[k]['new', r][1] for r in ('old', 'new')) for k in K]))
say('cheapest of all four paths', np.array([min(x[2] for x in R[k].values()) for k in K]), np.array([min(x[3] for x in R[k].values()) for k in K]))
