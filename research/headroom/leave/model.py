"""model.py     The best rule for leaving a game, by the model of `patient_rule.py`: the expected final count is a walk without drift, a game costs time, restarts are free apart from the floor.
Times the records an hour against Bound alone (proof only, at 32.6 s a game as counted live). Model only, to see whether it is worth measuring."""
import sys, os, contextlib, io, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
def study(T, floor, pps=4., start=2., noise=0.):
    sys.argv = ['', str(T), '0']
    with contextlib.redirect_stdout(io.StringIO()): sys.modules.pop('patient_rule', None); import patient_rule as m
    x, n, step = m.x, m.n, m.STEP * 1.; lo, hi = 0., 1.; sec = 1 / pps; w = max(floor, start)
    def best(lam):
        """Most of P - lam * seconds from the first lock on; also P and seconds of that rule."""
        P = (x <= T + .5 - m.MEAN).astype(float); t = np.zeros_like(x); cut = []
        for i in reversed(range(n)):
            spent = start + i * step * sec; paid = max(0., step * sec - max(0., min(step * sec, floor - spent)))      # inside the floor time is free
            P, t = m.ahead(P, 0), m.ahead(t, 0) + paid; go = P - lam * t > 0; P, t = P * go, t * go; cut.append((i, x[go].max() if go.any() else -99))
        z = int(np.argmin(abs(x))); return P[z], t[z] + w, cut[::-1]
    a, b = 0., 1.
    for _ in range(60):
        lam = (a * b) ** .5 if a else b / 10; P, t, cut = best(lam)
        if P > lam * t: a = lam
        else: b = lam
        if a and b / a < 1.0005: break
    P, t, cut = best(a); return P / t * 3600, t, P, cut, m
for T in (165, 161, 156):
    for floor in (10., 5.):
        r, t, P, cut, m = study(T, floor); b = m.play(m.lo, m.none, .6); full = m.play(99, m.none, .6)[0] * m.play(99, m.none, .6)[1]
        show = {k: v for i, v in cut for k in [round(i * m.STEP)] if k % 20 < m.STEP and k}
        print(f'target {T}, at least {floor:.0f} s a try: {r / b[0]:.2f} times Bound, {t:.1f} s a try, one hit in {1 / r:,.0f} h; leave when the expected count is above ' + ', '.join(f'{m.MEAN + v:.0f} at lock {k}' for k, v in show.items()))
