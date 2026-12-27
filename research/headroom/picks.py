"""picks.py DIR   For a judge that never uses our nets: every measured board where 48 futures of eight locks prefer another lock than V2 Wide's own.
Writes picks.tsv.gz (seed, lock, own lock, preferred lock as `headroom_boards` writes them, observation) and what fresh futures of four locks say."""
import sys, os, gzip, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import words as w
S = sys.argv[1].rstrip('/') + '/'; B = w.measured(S + 'main.csv'); F = w.words([S + 'followed.tsv']); g, names, n = [], [], 0; out = gzip.GzipFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'picks.tsv.gz'), 'wb', mtime=0)
for l in open(S + 'many.tsv'):
    s, t, v, o = l.rstrip('\n').split('\t'); k = s, int(t); v = v.split(';'); c = B[k][1]; j = min((x[:len(c[0])].mean() - c[0][:len(x)].mean() if i else 0., i) for i, x in enumerate(c))[1]
    if j: out.write('\t'.join([s, t, v[0], v[j], o + '\n']).encode()); n += 1
    if j and k in F: f = F[k]['fw1@4']; g.append(f[0] - f[j]); names.append(s)
g = np.array(g); t, k, R = w.weigh(names); print(f'{n} of {len(B)} boards; in 36 fresh futures of four locks the preferred lock is better by %.4f [%.4f, %.4f] rows a board, on {len(g)} boards' % w.ratio(g, np.ones(len(g)), t, k, R), f'\nas a share of the pace over all {len(B)} boards: {100 * g.sum() / len(B) / w.PACE:.2f}%')
