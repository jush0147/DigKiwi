"""console_rule.py     The thresholds the console's engine works out for itself (Leave::most, a grid of 0.1 from 145), as console_rule.json, for the splitting runs. Checks them against values the engine printed."""
import json, os, numpy as np, rule
rule.H = .1; rule.x = np.arange(700) * .1 + 145; rule.S0, rule.S1 = .655 ** .5, .2073 ** .5
out = {T: [round(float(c), 2) for c in rule.solve(T)[2]] for T in (160, 165, 172)}
for T, n, c in ((165, 32, 182.5), (165, 34, 182.4), (165, 40, 182.), (165, 42, 181.9), (165, 133, 174.9), (172, 32, 183.3), (172, 58, 182.6), (172, 62, 182.5), (172, 157, 177.5)): assert abs(out[T][n] - c) < 1e-6, (T, n, c, out[T][n])
json.dump({'fit': [-8.126, 1.8588, 1.286], 'leave_above': out}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'console_rule.json'), 'w'))
