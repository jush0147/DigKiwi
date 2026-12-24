"""Not registered. Is a plan that fell more often a plan the evaluation overrates? Usage: after.py research/beam_loss/results"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('research/beam_loss/read.py').read())
m = other; n = m.sum(); se = won[m].std(ddof=1) / n ** .5
claim = np.bincount(b, np.maximum(gain, 0), len(S)) / np.maximum(every, 1) / 1000
print(f'{n} boards where the lock changes: rows won {won[m].mean():+.3f} +- {se:.3f} between boards; better {np.mean(won[m] > 0):.0%}; plans promise {claim[m].mean():.3f} rows more there, {claim.mean():.3f} on all boards')
print('all boards: promised', ci(lambda i: claim[i].mean()), 'rows, won', ci(lambda i: won[i].mean()))
h = [np.array([S[i]['won'][j] / 256 for i in np.where(m)[0]]) for j in (0, 2)]; print(f'halves of the futures agree on the changed boards: correlation {np.corrcoef(*h)[0, 1]:.2f}')
for t in np.unique(seed): i = m & (seed == t); print(f'  seed {t}: {i.sum()} changed, {won[i].mean():+.3f}')
