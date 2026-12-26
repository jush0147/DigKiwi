"""How the loss after tryouts depends on the loss before. fit.py FILE..   Slopes of log against log, for the families of players."""
import sys, csv, math, collections
D = collections.defaultdict(dict); rate = {}
for f in sys.argv[1:]:
    for r in csv.DictReader(open(f)): D[r['game'], r['family'], float(r['size'])][r['tryout']] = float(r['loss']); rate[r['game']] = float(r['rate'])
def slope(x, y):
    x, y = [math.log(v) for v in x], [math.log(v) for v in y]; n = len(x); a, b = sum(x) / n, sum(y) / n
    return sum((p - a) * (q - b) for p, q in zip(x, y)) / sum((p - a)**2 for p in x)
K = ['1', '2', '4', '8', 'all', 'twice']
for g in rate:
    print(f'\n{g}: best {rate[g]:.4f} rows a lock. Loss in % of that, then what is left of it after tryouts')
    print(f'{"":12}{"loss %":>8}' + ''.join(f'{k:>9}' for k in K) + '   share of the exact gain by 2 more')
    for k, d in D.items():
        if k[0] == g: print(f'{k[1]:6}{k[2]:<6}{100 * d["none"] / rate[g]:8.3f}' + ''.join(f'{d[x] / d["none"]:9.3f}' for x in K) + f'{(d["none"] - d["2"]) / (d["none"] - d["all"]):9.2f}')
    for fam in ('mix', 'noise', 'deep'):
        v = [d for k, d in D.items() if k[:2] == (g, fam)]
        print(f'  slope {fam:6}' + ', '.join(f'{x}: {slope([d["none"] for d in v], [d[x] for d in v]):.2f}' for x in K[:5]) + ' | second round against first: %.2f' % slope([d['all'] for d in v], [d['twice'] for d in v]))
