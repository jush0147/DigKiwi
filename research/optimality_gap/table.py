"""Losses against the exact optimum, and which leaves resemble the real game."""
import csv, sys
for path in sys.argv[1:]:
    rows = [l for l in open(path)]
    print(rows[0].strip())
    d = {}
    for r in csv.DictReader(l for l in rows if l[0] != '#'):
        d[r['leaf'], int(r['depth']), int(r['worlds']), int(r['beam']), r['clip']] = float(r['loss_percent']), float(r['se'])
    for leaf in dict.fromkeys(k[0] for k in d):
        c = {k[1]: v for k, v in d.items() if k[0] == leaf and k[2:] == (12, 256, '0')}
        best = min(c, key=lambda x: c[x][0])
        n = lambda x: 1 / (1 - c[x][0] / 100)  # pieces relative to optimal play
        s1 = 100 * (n(0) / n(best) - 1); s2 = 100 * (n(0) - n(1)) / (n(0) - n(best))
        s3 = 100 * (n(best + 6) / n(best) - 1) if best + 6 in c else None
        ok = 5 <= s1 <= 11 and s2 >= 50 and (s3 is None or -.5 <= s3 <= 3)
        print(f'{leaf:9}', ' '.join(f'd{x}:{c[x][0]:.2f}' for x in c), f'| best d{best} loss {c[best][0]:.2f}+-{c[best][1]:.2f}% | S1 {s1:.1f}% S2 {s2:.0f}% S3 {"n/a" if s3 is None else f"{s3:+.1f}%"}', 'MATCH' if ok and s3 is not None else 'partial' if ok else '')
    for k, v in d.items():
        if k[2:] != (12, 256, '0'): print(f'{k[0]:9} d{k[1]} worlds {k[2]} beam {k[3]} clip {k[4]}: {v[0]:.2f}+-{v[1]:.2f}%')
