"""How much proofs and odds can each save. Usage: python3 stopping.py games_15000.csv.gz
Input: 2aacb765:research/convert_paired_eval/results/games_15000.csv.gz"""
import csv, gzip, statistics as st, sys
rows = [r for r in csv.DictReader(gzip.open(sys.argv[1], 'rt')) if r['strategy'] == 'wide_v2' and r['status'] == 'finish']
n = [int(r['pieces']) for r in rows]
rate = st.mean(int(r['digs_at_161']) for r in rows) / 161
print(f'{len(rows)} games, mean {st.mean(n):.2f}, 100 rows at the steady rate {100 / rate:.2f}, the ending saves {100 / rate - st.mean(n):.2f} pieces')
print('One check after lock 100, thresholds chosen in-sample, 4 PPS')
for t in (170, 173, 175):
    for setup in (3, 10):
        cost = lambda k: sum((min(a, t) if int(r['digs_at_100']) >= k else 100) / 4 + setup for a, r in zip(n, rows))
        kept = lambda k: sum(a <= t and int(r['digs_at_100']) >= k for a, r in zip(n, rows))
        base = kept(0) / cost(0)
        gain, k = max((kept(k) / cost(k) / base, k) for k in range(50, 63))
        print(f'  <={t} setup {setup:2}s: quit below {k} rows, hits kept {kept(k)}/{kept(0)}, hits per hour x{gain:.2f}')
print('Target near 161 at 3.70 PPS. Proof stops at lock 118.36 (#83, Inc-8k). Odds: c21080be renewal_dp.py, <=162')
for setup, full, opt, keep in ((2, 45.8, 5.2, .619), (5, 48.8, 11.0, .868), (10, 53.8, 16.0, .868)):
    proof = setup + 118.36 / 3.7
    print(f'  setup {setup:2}s: proof x{full / proof:.2f} over full play, odds x{keep * proof / opt:.2f} over proof, one lock earlier proof +{100 / 3.7 / proof:.1f}%')
