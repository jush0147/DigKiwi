"""Paired complete-game summary. Usage: python3 paired.py CSV [BASE]"""
import csv, math, statistics as st, sys
base = sys.argv[2] if len(sys.argv) > 2 else 'wide'
g, cpu, fail = {}, {}, {}
for r in csv.DictReader(open(sys.argv[1])):
    if r['rows'] == '100': g.setdefault(r['arm'], {})[r['seed']] = int(r['pieces'])
    else: fail[r['arm']] = fail.get(r['arm'], 0) + 1
    cpu.setdefault(r['arm'], []).append(float(r['seconds']))
for arm, d in g.items():
    x = list(d.values())
    s = f'{arm}: n {len(x)} fail {fail.get(arm, 0)} mean {st.mean(x):.2f} sd {st.stdev(x):.2f} best {min(x)} <=175 {sum(a <= 175 for a in x)} cpu {st.mean(cpu[arm]):.1f}s'
    if arm != base:
        k = [d[i] - g[base][i] for i in d if i in g[base]]
        m, e = st.mean(k), st.stdev(k) / math.sqrt(len(k))
        s += f' | vs {base} n {len(k)} {m:+.2f} [{m - 1.96 * e:+.2f}, {m + 1.96 * e:+.2f}] W/T/L {sum(a < 0 for a in k)}/{sum(a == 0 for a in k)}/{sum(a > 0 for a in k)}'
    print(s)
