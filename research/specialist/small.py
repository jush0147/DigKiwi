"""small.py CSV..: the gain of a player that only wants extreme luck over the best player on average, in games of 156 locks."""
import csv, sys, math
R = [r for f in sys.argv[1:] for r in csv.DictReader(open(f))]
for g in dict.fromkeys(r['game'] for r in R):
    print(g)
    for t in dict.fromkeys(r['theta'] for r in R):
        q = {r['player']: r for r in R if r['game'] == g and r['theta'] == t}
        if not q: continue
        s, th = q['specialist'], float(t); L = float(s['growth']); I = th * float(s['lucky_rate']) - L
        out = f"  theta {t}: exponent per lock {I:.3f}, lucky rate {float(s['lucky_rate']):.3f} against {float(q['mean']['mean_rate']):.3f}, one piece is worth x{math.exp(L):.2f}"
        for n in ('mean', 'mean_value_lucky_choice', 'rough'):
            d = 156 * (L - float(q[n]['growth'])); own, top = 156 * float(q[n]['slip_own_lucky_boards']), 156 * float(q[n]['slip_best_lucky_boards'])
            out += f"\n     {n:24} specialist x{math.exp(d):8.2f} = {d / L:5.2f} pieces | log gap {d:6.3f}, slip on own lucky boards {own:6.3f} ({own / d:.2f}), on the specialist's {top:6.3f} ({top / d:.2f})"
        print(out + f"\n     mean rows per lock given up by the specialist {100 * (1 - float(s['mean_rate']) / float(q['mean']['mean_rate'])):.2f}%")
